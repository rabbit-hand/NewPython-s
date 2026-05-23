import sys
from pathlib import Path
from typing import Optional
import re

# Pre-compiled regex patterns (only for complex patterns)
BRACKET_STRINGS_RE = re.compile(r"\[([^\]]*)\]")

# Security constants
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_LINE_LENGTH = 10000
ALLOWED_EXTENSIONS = {'.newpy', '.py', '.txt'}

# Block headers as a set for O(1) lookup
BLOCK_HEADERS = {
    'if', 'for', 'while', 'def', 'class', 'try', 'except', 'finally', 'with', 'elif', 'else'
}

# Operators for simple call detection
OPERATORS = set('+-*/%<>=&|^!:,()[]{}')


def is_identifier(s: str) -> bool:
    """Fast identifier check without regex."""
    if not s:
        return False
    if not (s[0].isalpha() or s[0] == '_'):
        return False
    for c in s[1:]:
        if not (c.isalnum() or c in '_.'):
            return False
    return True


def has_operator(s: str) -> bool:
    """Fast operator check without regex."""
    return any(c in OPERATORS for c in s)


def convert_bracket_strings(line: str) -> str:
    """Convert bracket strings to quoted strings."""
    result = []
    in_brackets = False
    i = 0
    n = len(line)
    
    while i < n:
        if line[i] == '[' and not in_brackets:
            result.append('"')
            in_brackets = True
            i += 1
        elif line[i] == ']' and in_brackets:
            result.append('"')
            in_brackets = False
            i += 1
        elif line[i] == '"' and in_brackets:
            result.append('\\"')
            i += 1
        else:
            result.append(line[i])
            i += 1
    
    return ''.join(result)


def convert_lambda(line: str) -> str:
    """Convert lambda syntax without colon."""
    # Find "lambda" keyword
    idx = line.find('lambda')
    if idx == -1:
        return line
    
    # Skip "lambda" and whitespace
    i = idx + 6
    while i < len(line) and line[i].isspace():
        i += 1
    
    # Collect arguments
    arg_start = i
    while i < len(line) and not line[i].isspace():
        i += 1
    
    if i > arg_start:
        args = line[arg_start:i].split()
        args_str = ', '.join(args)
    else:
        args_str = ''
    
    # Skip to body
    while i < len(line) and line[i].isspace():
        i += 1
    
    body_start = i
    # Find end of body (simplified)
    while i < len(line) and line[i] not in '\n\r':
        i += 1
    
    body = line[body_start:i]
    
    return line[:idx] + f"lambda {args_str}: {body}"


def convert_print(line: str) -> str:
    """Convert print statements."""
    idx = line.find('print ')
    if idx == -1:
        return line
    
    # Get indent
    indent_end = 0
    while indent_end < len(line) and line[indent_end].isspace():
        indent_end += 1
    indent = line[:indent_end]
    
    # Process tokens after "print"
    i = idx + 6
    while i < len(line) and line[i].isspace():
        i += 1
    
    # Tokenize
    tokens = []
    token_start = i
    in_string = False
    string_char = None
    
    while i < len(line):
        c = line[i]
        if not in_string:
            if c in '"\'':
                in_string = True
                string_char = c
            elif c.isspace():
                if i > token_start:
                    tokens.append(line[token_start:i])
                while i < len(line) and line[i].isspace():
                    i += 1
                token_start = i
                continue
        else:
            if c == string_char:
                in_string = False
        i += 1
    
    if i > token_start:
        tokens.append(line[token_start:i])
    
    # Convert function call syntax
    converted = []
    j = 0
    while j < len(tokens):
        token = tokens[j]
        if j + 1 < len(tokens) and is_identifier(token):
            # Check if next token is an argument
            next_token = tokens[j + 1]
            if is_identifier(next_token) or (next_token.startswith('"') or next_token.startswith("'")):
                converted.append(f"{token}({next_token})")
                j += 2
                continue
        converted.append(token)
        j += 1
    
    return indent + f"print({', '.join(converted)})"


def convert_def(line: str) -> str:
    """Convert function definition."""
    stripped = line.strip()
    if not stripped.startswith('def '):
        return line
    
    # Get function name
    i = 4
    while i < len(stripped) and stripped[i].isspace():
        i += 1
    
    name_start = i
    while i < len(stripped) and (stripped[i].isalnum() or stripped[i] == '_'):
        i += 1
    
    name = stripped[name_start:i]
    
    # Get parameters
    while i < len(stripped) and stripped[i].isspace():
        i += 1
    
    params_start = i
    while i < len(stripped) and stripped[i] not in '\n\r':
        i += 1
    
    params = stripped[params_start:i]
    if params:
        param_list = params.split()
        params_str = ', '.join(param_list)
    else:
        params_str = ''
    
    return f"def {name}({params_str}):"


def convert_class(line: str) -> str:
    """Convert class definition."""
    stripped = line.strip()
    if not stripped.startswith('class '):
        return line
    
    # Get class name
    i = 6
    while i < len(stripped) and stripped[i].isspace():
        i += 1
    
    name_start = i
    while i < len(stripped) and (stripped[i].isalnum() or stripped[i] == '_'):
        i += 1
    
    name = stripped[name_start:i]
    
    # Get base classes
    while i < len(stripped) and stripped[i].isspace():
        i += 1
    
    bases_start = i
    while i < len(stripped) and stripped[i] not in '\n\r':
        i += 1
    
    bases = stripped[bases_start:i]
    if bases and not bases.isspace():
        base_list = bases.split()
        bases_str = ', '.join(base_list)
        return f"class {name}({bases_str}):"
    
    return f"class {name}():"


def convert_block_header(line: str) -> str:
    """Convert block headers to add colons."""
    stripped = line.strip()
    
    if stripped == 'else':
        return 'else:'
    if stripped == 'finally':
        return 'finally:'
    if stripped == 'except':
        return 'except:'
    if stripped.startswith('except '):
        return stripped + ':'
    if stripped.startswith('elif '):
        return stripped + ':'
    if stripped.startswith('with '):
        return stripped + ':'
    if stripped.startswith('if ') or stripped.startswith('while '):
        return stripped + ':'
    if stripped.startswith('for '):
        # Handle "for x in y"
        head = stripped[4:].strip()
        in_idx = head.find(' in ')
        if in_idx != -1:
            target = head[:in_idx].strip()
            iterable = head[in_idx + 4:].strip()
            iterable = convert_simple_call(iterable)
            return f"for {target} in {iterable}:"
        return stripped + ':'
    if stripped == 'try':
        return 'try:'
    
    return stripped


def convert_simple_call(expr: str) -> str:
    """Convert simple function call syntax."""
    if has_operator(expr):
        return expr
    
    tokens = expr.split()
    if len(tokens) <= 1:
        return expr
    
    target = tokens[0]
    if not is_identifier(target):
        return expr
    
    args = ', '.join(tokens[1:])
    return f"{target}({args})"


def convert_assignment_or_expression(line: str) -> str:
    """Convert assignments and expressions."""
    indent_end = 0
    while indent_end < len(line) and line[indent_end].isspace():
        indent_end += 1
    indent = line[:indent_end]
    stripped = line[indent_end:].strip()
    
    if stripped.startswith('return '):
        rest = stripped[7:].strip()
        return indent + 'return ' + convert_simple_call(rest)
    
    eq_idx = stripped.find('=')
    if eq_idx != -1 and '==' not in stripped:
        left = stripped[:eq_idx].strip()
        right = stripped[eq_idx + 1:].strip()
        return indent + left + ' = ' + convert_simple_call(right)
    
    # Check if it's a call line
    tokens = stripped.split()
    if len(tokens) >= 2 and is_identifier(tokens[0]):
        return indent + convert_simple_call(stripped)
    
    return line


def convert_line(line: str) -> Optional[str]:
    """Convert a single line."""
    stripped = line.strip()
    if not stripped:
        return line
    if stripped == 'end':
        return None
    
    line = convert_bracket_strings(line)
    line = convert_lambda(line)
    
    if stripped.startswith('print '):
        return convert_print(line)
    
    indent_end = 0
    while indent_end < len(line) and line[indent_end].isspace():
        indent_end += 1
    indent = line[:indent_end]
    stripped = line[indent_end:].strip()
    
    if stripped.startswith('def '):
        return indent + convert_def(stripped)
    if stripped.startswith('class '):
        return indent + convert_class(stripped)
    
    # Check for block headers
    first_word = stripped.split()[0] if stripped else ''
    if first_word in BLOCK_HEADERS:
        return indent + convert_block_header(stripped)
    
    return convert_assignment_or_expression(line)


def parse_newpython(source: str) -> str:
    """Parse NewPython source code."""
    lines = source.splitlines()
    
    # Validate end marker
    end_count = sum(1 for line in lines if line.strip() == 'end')
    if end_count > 1:
        raise ValueError("NewPython v2 requires exactly one final 'end' line.")
    if end_count == 1 and lines[-1].strip() != 'end':
        raise ValueError("The single 'end' marker must appear only at the end of the script.")
    
    converted = []
    for line in lines:
        result = convert_line(line)
        if result is not None:
            converted.append(result)
    
    return '\n'.join(converted)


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


def convert_file(path: Path) -> str:
    """Convert NewPython file with security validation."""
    validate_path(path)
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        raise ValueError("File encoding must be UTF-8")
    except OSError as e:
        raise ValueError(f"Cannot read file: {e}")
    
    validate_source(text)
    return parse_newpython(text)


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print('Usage: python newpython_parser_opt.py <source.newpy>')
        return 1
    source_path = Path(argv[0])
    try:
        result = convert_file(source_path)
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
