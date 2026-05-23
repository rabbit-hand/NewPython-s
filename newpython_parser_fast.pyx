# cython: language_level=3
# cython: boundscheck=False
# cython: wraparound=False
# cython: initializedcheck=False
# cython: cdivision=True
# cython: infer_types=True

from libc.stdlib cimport malloc, free
from libc.string cimport strlen, memcpy, strcmp
from libc.stdio cimport printf
import sys
from pathlib import Path
from typing import Optional

# Security constants
cdef long MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
cdef int MAX_LINE_LENGTH = 10000
ALLOWED_EXTENSIONS = {'.newpy', '.py', '.txt'}

# Block headers set
cdef set BLOCK_HEADERS = {
    b'if', b'for', b'while', b'def', b'class', b'try', 
    b'except', b'finally', b'with', b'elif', b'else'
}

cdef inline bint is_space(char c) nogil:
    return c == b' ' or c == b'\t' or c == b'\n' or c == b'\r'

cdef inline bint is_alpha(char c) nogil:
    return (b'a' <= c <= b'z') or (b'A' <= c <= b'Z')

cdef inline bint is_digit(char c) nogil:
    return b'0' <= c <= b'9'

cdef inline bint is_underscore(char c) nogil:
    return c == b'_'

cdef inline bint is_identifier_start(char c) nogil:
    return is_alpha(c) or is_underscore(c)

cdef inline bint is_identifier_char(char c) nogil:
    return is_identifier_start(c) or is_digit(c) or c == b'.'

cdef inline int skip_whitespace(const char* s, int pos) nogil:
    while is_space(s[pos]):
        pos += 1
    return pos

cdef inline int find_char(const char* s, char c, int start, int max_len) nogil:
    cdef int i
    for i in range(start, max_len):
        if s[i] == c:
            return i
    return -1

cdef inline bint starts_with(const char* s, const char* prefix, int s_len, int prefix_len) nogil:
    if s_len < prefix_len:
        return False
    cdef int i
    for i in range(prefix_len):
        if s[i] != prefix[i]:
            return False
    return True

cdef bytes convert_bracket_string(const char* line, int length):
    cdef char* result = <char*>malloc(length * 2 + 1)
    if not result:
        raise MemoryError()
    
    cdef int i = 0
    cdef int j = 0
    cdef bint in_brackets = False
    
    while i < length:
        if line[i] == b'[' and not in_brackets:
            result[j] = b'"'
            j += 1
            i += 1
            in_brackets = True
        elif line[i] == b']' and in_brackets:
            result[j] = b'"'
            j += 1
            i += 1
            in_brackets = False
        elif line[i] == b'"' and in_brackets:
            result[j] = b'\\'
            j += 1
            result[j] = b'"'
            j += 1
            i += 1
        else:
            result[j] = line[i]
            j += 1
            i += 1
    
    result[j] = b'\0'
    cdef bytes py_result = result[:j]
    free(result)
    return py_result

cdef bytes convert_lambda(const char* line, int length):
    # Find "lambda" keyword
    cdef int lambda_pos = -1
    cdef int i
    cdef bytes lambda_bytes = b'lambda'
    cdef int lambda_len = 6
    
    for i in range(length - lambda_len):
        if line[i] == b'l' and starts_with(line + i, "lambda", length - i, lambda_len):
            lambda_pos = i
            break
    
    if lambda_pos == -1:
        return line[:length]
    
    # Skip "lambda" and whitespace
    i = lambda_pos + lambda_len
    i = skip_whitespace(line, i)
    
    # Collect arguments
    cdef list args = []
    cdef int arg_start = i
    
    while i < length and not is_space(line[i]):
        i += 1
    
    if i > arg_start:
        args.append(line[arg_start:i].decode('utf-8'))
    
    # Skip to body
    i = skip_whitespace(line, i)
    cdef int body_start = i
    
    # Find end of body (simplified - just take rest of line)
    while i < length and not (line[i] == b'\n' or line[i] == b'\r'):
        i += 1
    
    cdef bytes body = line[body_start:i]
    cdef bytes args_str = b', '.join(args).encode('utf-8')
    
    # Reconstruct
    cdef bytes prefix = line[:lambda_pos]
    cdef bytes suffix = b": " + body
    return prefix + b"lambda " + args_str + suffix

cdef bytes convert_print(const char* line, int length):
    cdef int print_pos = -1
    cdef bytes print_bytes = b'print '
    cdef int print_len = 6
    
    for i in range(length - print_len):
        if line[i] == b'p' and starts_with(line + i, "print ", length - i, print_len):
            print_pos = i
            break
    
    if print_pos == -1:
        return line[:length]
    
    # Get indent
    cdef int indent_end = skip_whitespace(line, 0)
    cdef bytes indent = line[:indent_end]
    
    # Process tokens after "print"
    cdef int i = print_pos + print_len
    i = skip_whitespace(line, i)
    
    cdef list tokens = []
    cdef int token_start = i
    
    while i < length:
        if is_space(line[i]):
            if i > token_start:
                tokens.append(line[token_start:i].decode('utf-8'))
            i = skip_whitespace(line, i)
            token_start = i
        else:
            i += 1
    
    if i > token_start:
        tokens.append(line[token_start:i].decode('utf-8'))
    
    # Convert function call syntax
    cdef list converted = []
    cdef int j = 0
    while j < len(tokens):
        token = tokens[j]
        if j + 1 < len(tokens):
            next_token = tokens[j + 1]
            # Check if token looks like a function and next is an arg
            if all(is_identifier_start(c.encode()[0]) or c == '.' for c in token):
                converted.append(f"{token}({next_token})")
                j += 2
                continue
        converted.append(token)
        j += 1
    
    cdef bytes tokens_str = b', '.join(converted).encode('utf-8')
    return indent + b"print(" + tokens_str + b")"

cdef bytes convert_def(const char* line, int length):
    cdef int def_pos = -1
    cdef bytes def_bytes = b'def '
    cdef int def_len = 4
    
    for i in range(length - def_len):
        if line[i] == b'd' and starts_with(line + i, "def ", length - i, def_len):
            def_pos = i
            break
    
    if def_pos == -1:
        return line[:length]
    
    # Get function name
    cdef int i = def_pos + def_len
    i = skip_whitespace(line, i)
    cdef int name_start = i
    
    while i < length and is_identifier_char(line[i]):
        i += 1
    
    cdef bytes name = line[name_start:i]
    
    # Get parameters
    i = skip_whitespace(line, i)
    cdef int params_start = i
    
    while i < length and not (line[i] == b'\n' or line[i] == b'\r'):
        i += 1
    
    cdef bytes params = line[params_start:i]
    # Split and rejoin params
    cdef list param_list = params.decode('utf-8').split()
    cdef bytes params_str = b', '.join(param_list).encode('utf-8')
    
    return b"def " + name + b"(" + params_str + b"):"

cdef bytes convert_class(const char* line, int length):
    cdef int class_pos = -1
    cdef bytes class_bytes = b'class '
    cdef int class_len = 6
    
    for i in range(length - class_len):
        if line[i] == b'c' and starts_with(line + i, "class ", length - i, class_len):
            class_pos = i
            break
    
    if class_pos == -1:
        return line[:length]
    
    # Get class name
    cdef int i = class_pos + class_len
    i = skip_whitespace(line, i)
    cdef int name_start = i
    
    while i < length and is_identifier_char(line[i]):
        i += 1
    
    cdef bytes name = line[name_start:i]
    
    # Get base classes
    i = skip_whitespace(line, i)
    cdef int bases_start = i
    
    while i < length and not (line[i] == b'\n' or line[i] == b'\r'):
        i += 1
    
    cdef bytes bases = line[bases_start:i]
    
    if not bases or bases.isspace():
        return b"class " + name + b"():"
    
    cdef list base_list = bases.decode('utf-8').split()
    cdef bytes bases_str = b', '.join(base_list).encode('utf-8')
    
    return b"class " + name + b"(" + bases_str + b"):"

cdef bytes convert_block_header(const char* line, int length):
    cdef int i = skip_whitespace(line, 0)
    cdef bytes indent = line[:i]
    cdef bytes stripped = line[i:length].strip()
    
    if stripped == b'else':
        return indent + b'else:'
    if stripped == b'finally':
        return indent + b'finally:'
    if stripped == b'except':
        return indent + b'except:'
    if stripped.startswith(b'except '):
        return indent + stripped + b':'
    if stripped.startswith(b'elif '):
        return indent + stripped + b':'
    if stripped.startswith(b'with '):
        return indent + stripped + b':'
    if stripped.startswith(b'if ') or stripped.startswith(b'while '):
        return indent + stripped + b':'
    if stripped.startswith(b'for '):
        # Handle "for x in y"
        cdef bytes head = stripped[4:].strip()
        cdef int in_pos = head.find(b' in ')
        if in_pos != -1:
            cdef bytes target = head[:in_pos].strip()
            cdef bytes iterable = head[in_pos + 4:].strip()
            iterable = convert_simple_call(iterable)
            return indent + b"for " + target + b" in " + iterable + b":"
        return indent + stripped + b':'
    if stripped == b'try':
        return indent + b'try:'
    return line[:length]

cdef bytes convert_simple_call(const char* expr, int length):
    # Check if contains operators
    cdef bint has_operator = False
    cdef bytes operators = b'+-*/%<>=&|^!:,()[]{}'
    cdef int i
    for i in range(length):
        if expr[i] in operators:
            has_operator = True
            break
    
    if has_operator:
        return expr[:length]
    
    # Split by whitespace
    cdef list tokens = expr[:length].decode('utf-8').split()
    if len(tokens) <= 1:
        return expr[:length]
    
    cdef bytes target = tokens[0].encode('utf-8')
    
    # Check if target is identifier
    cdef bint is_ident = True
    for i in range(len(target)):
        if not is_identifier_start(target[i]) and not is_digit(target[i]) and target[i] != b'.':
            is_ident = False
            break
    
    if not is_ident:
        return expr[:length]
    
    cdef bytes args = b', '.join(tokens[1:]).encode('utf-8')
    return target + b"(" + args + b")"

cdef bytes convert_assignment_or_expression(const char* line, int length):
    cdef int indent_end = skip_whitespace(line, 0)
    cdef bytes indent = line[:indent_end]
    cdef bytes stripped = line[indent_end:length].strip()
    
    if stripped.startswith(b'return '):
        cdef bytes rest = stripped[7:].strip()
        rest = convert_simple_call(rest, len(rest))
        return indent + b'return ' + rest
    
    cdef int eq_pos = stripped.find(b'=')
    if eq_pos != -1 and stripped.find(b'==') == -1:
        cdef bytes left = stripped[:eq_pos].strip()
        cdef bytes right = stripped[eq_pos + 1:].strip()
        right = convert_simple_call(right, len(right))
        return indent + left + b' = ' + right
    
    # Check if it's a call line
    cdef list tokens = stripped.decode('utf-8').split()
    if len(tokens) >= 2:
        cdef bytes first = tokens[0].encode('utf-8')
        cdef bint is_ident = True
        for i in range(len(first)):
            if not is_identifier_start(first[i]) and not is_digit(first[i]) and first[i] != b'.':
                is_ident = False
                break
        if is_ident:
            cdef bytes converted = convert_simple_call(stripped, len(stripped))
            return indent + converted
    
    return line[:length]

cdef bytes convert_line(const char* line, int length):
    cdef int i = skip_whitespace(line, 0)
    if i >= length:
        return line[:length]
    
    cdef bytes stripped = line[i:length].strip()
    if not stripped:
        return line[:length]
    
    if stripped == b'end':
        return b''
    
    cdef bytes result = convert_bracket_string(line, length)
    result = convert_lambda(result, len(result))
    
    if stripped.startswith(b'print '):
        return convert_print(result, len(result))
    
    i = skip_whitespace(result, 0)
    stripped = result[i:len(result)].strip()
    
    if stripped.startswith(b'def '):
        cdef bytes indent = result[:i]
        return indent + convert_def(stripped, len(stripped))
    
    if stripped.startswith(b'class '):
        indent = result[:i]
        return indent + convert_class(stripped, len(stripped))
    
    # Check for block headers
    cdef bint is_block = False
    for header in BLOCK_HEADERS:
        if stripped.startswith(header + b' ') or stripped == header:
            is_block = True
            break
    
    if is_block:
        indent = result[:i]
        return indent + convert_block_header(stripped, len(stripped))
    
    return convert_assignment_or_expression(result, len(result))

def parse_newpython_fast(bytes source):
    """Ultra-fast NewPython parser using Cython."""
    cdef list lines = source.split(b'\n')
    cdef int end_count = 0
    cdef int last_end_pos = -1
    cdef int i
    
    # Count 'end' lines
    for i in range(len(lines)):
        if lines[i].strip() == b'end':
            end_count += 1
            last_end_pos = i
    
    if end_count > 1:
        raise ValueError("NewPython v2 requires exactly one final 'end' line.")
    
    if end_count == 1 and last_end_pos != len(lines) - 1:
        raise ValueError("The single 'end' marker must appear only at the end of the script.")
    
    cdef list converted = []
    cdef bytes line
    cdef bytes result
    
    for line in lines:
        result = convert_line(line, len(line))
        if result:
            converted.append(result)
    
    return b'\n'.join(converted).decode('utf-8')

def validate_path(path: Path) -> None:
    """Validate file path for security."""
    try:
        abs_path = path.resolve()
    except (OSError, RuntimeError) as e:
        raise ValueError(f"Invalid path: {e}")
    
    if not abs_path.exists():
        raise ValueError(f"File not found: {abs_path}")
    if not abs_path.is_file():
        raise ValueError(f"Path is not a file: {abs_path}")
    
    if abs_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError(f"File extension not allowed: {abs_path.suffix}. Allowed: {ALLOWED_EXTENSIONS}")
    
    try:
        file_size = abs_path.stat().st_size
        if file_size > MAX_FILE_SIZE:
            raise ValueError(f"File too large: {file_size} bytes (max: {MAX_FILE_SIZE} bytes)")
        if file_size == 0:
            raise ValueError("File is empty")
    except OSError as e:
        raise ValueError(f"Cannot read file size: {e}")

def validate_source(source: str) -> None:
    """Validate source code for security."""
    if not source:
        raise ValueError("Source code is empty")
    
    lines = source.splitlines()
    if len(lines) > 100000:
        raise ValueError(f"Too many lines: {len(lines)} (max: 100000)")
    
    for i, line in enumerate(lines, 1):
        if len(line) > MAX_LINE_LENGTH:
            raise ValueError(f"Line {i} too long: {len(line)} characters (max: {MAX_LINE_LENGTH})")

def convert_file_fast(path: Path) -> str:
    """Convert NewPython file with security validation (fast version)."""
    validate_path(path)
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        raise ValueError("File encoding must be UTF-8")
    except OSError as e:
        raise ValueError(f"Cannot read file: {e}")
    
    validate_source(text)
    return parse_newpython_fast(text.encode('utf-8'))

def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print('Usage: python newpython_parser_fast.py <source.newpy>')
        return 1
    source_path = Path(argv[0])
    try:
        result = convert_file_fast(source_path)
        print(result)
        return 0
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
