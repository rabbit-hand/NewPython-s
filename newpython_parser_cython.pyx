# cython: language_level=3
# cython: boundscheck=False
# cython: initializedcheck=False
# cython: cdivision=True
# cython: infer_types=True
# cython: embedsignature=False

import re
from libc.stdlib cimport malloc, free
from libc.string cimport strlen, memcpy
import sys
from pathlib import Path
from typing import Optional

# Pre-compiled regex patterns (compiled at module level for speed)
cdef object BRACKET_STRINGS_RE = re.compile(r"\[([^\]]*)\]")
cdef object LAMBDA_RE = re.compile(r"\blambda\s+([A-Za-z_][A-Za-z0-9_]*(?:\s+[A-Za-z_][A-Za-z0-9_]*)*?)\s+(.+)")
cdef object DEF_RE = re.compile(r'^def\s+([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$')
cdef object CLASS_RE = re.compile(r'^class\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$')
cdef object SIMPLE_CALL_RE = re.compile(r'[+\-*/%<>=&|^!:,()\[\]{}]')
cdef object IDENTIFIER_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_\.]*$')
cdef object WORD_ARG_RE = re.compile(r'^[A-Za-z0-9_\.]+$')
cdef object CALL_LINE_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_\.]*\s+[A-Za-z0-9_\.\s]+$')
cdef object KEYWORD_LINE_RE = re.compile(r'^(?:else|try|finally|except|elif|if|while|for|with)(?:\b|$)')
cdef object INDENT_RE = re.compile(r'^\s*')

# Security constants
cdef long MAX_FILE_SIZE = 10 * 1024 * 1024
cdef int MAX_LINE_LENGTH = 10000
ALLOWED_EXTENSIONS = {'.newpy', '.py', '.txt'}

cdef set BLOCK_HEADERS = {
    'if', 'for', 'while', 'def', 'class', 'try', 'except', 'finally', 'with', 'elif', 'else'
}

cdef str convert_bracket_strings(str line):
    return BRACKET_STRINGS_RE.sub(lambda m: f'"{m.group(1).replace("\"", "\\\"")}"', line)

cdef str convert_lambda(str line):
    match = LAMBDA_RE.search(line)
    if not match:
        return line
    args = ", ".join(match.group(1).split())
    body = match.group(2).strip()
    return line[:match.start()] + f"lambda {args}: {body}"

cdef str convert_print(str line):
    indent = INDENT_RE.match(line).group(0)
    stripped = line.strip()[len('print '):].strip()
    tokens = re.findall(r'"[^"]*"|\'[^\']*\'|\S+', stripped)
    converted = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if IDENTIFIER_RE.match(token) and i + 1 < len(tokens) and WORD_ARG_RE.match(tokens[i + 1]):
            args = [tokens[i + 1]]
            i += 2
            while i < len(tokens) and WORD_ARG_RE.match(tokens[i]):
                args.append(tokens[i])
                i += 1
            converted.append(f"{token}({', '.join(args)})")
            continue
        converted.append(token)
        i += 1
    return indent + f"print({', '.join(converted)})"

cdef str convert_def(str line):
    match = DEF_RE.match(line)
    if not match:
        return line
    name, params = match.groups()
    params = ', '.join(params.split()) if params else ''
    return f"def {name}({params}):"

cdef str convert_class(str line):
    match = CLASS_RE.match(line)
    if not match:
        return line
    name, bases = match.groups()
    if not bases:
        return f"class {name}():"
    bases = ', '.join(bases.split())
    return f"class {name}({bases}):"

cdef str convert_block_header(str line):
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
        head = stripped[4:].strip()
        if ' in ' in head:
            target, iterable = head.split(' in ', 1)
            iterable = convert_simple_call(iterable.strip())
            return f"for {target.strip()} in {iterable}:"
        return stripped + ':'
    if stripped == 'try':
        return 'try:'
    return stripped

cdef str convert_simple_call(str expr):
    if SIMPLE_CALL_RE.search(expr):
        return expr
    tokens = expr.split()
    if len(tokens) <= 1:
        return expr
    target = tokens[0]
    if not IDENTIFIER_RE.match(target):
        return expr
    return f"{target}({', '.join(tokens[1:])})"

cdef str convert_assignment_or_expression(str line):
    indent = INDENT_RE.match(line).group(0)
    stripped = line.strip()
    if stripped.startswith('return '):
        rest = stripped[len('return '):].strip()
        return indent + 'return ' + convert_simple_call(rest)
    if '=' in stripped and '==' not in stripped:
        left, right = stripped.split('=', 1)
        return indent + left.strip() + ' = ' + convert_simple_call(right.strip())
    if CALL_LINE_RE.match(stripped):
        return indent + convert_simple_call(stripped)
    return line

cdef object convert_line(str line):
    stripped = line.strip()
    if not stripped:
        return line
    if stripped == 'end':
        return None
    line = convert_bracket_strings(line)
    line = convert_lambda(line)
    if stripped.startswith('print '):
        return convert_print(line)
    indent = INDENT_RE.match(line).group(0)
    stripped = line.strip()
    if stripped.startswith('def '):
        return indent + convert_def(stripped)
    if stripped.startswith('class '):
        return indent + convert_class(stripped)
    if KEYWORD_LINE_RE.match(stripped):
        return indent + convert_block_header(line)
    return convert_assignment_or_expression(line)

def parse_newpython_cython(str source):
    """Ultra-fast NewPython parser using Cython with optimized regex."""
    cdef list lines = source.splitlines()
    cdef int end_count = 0
    cdef int i
    
    # Count 'end' lines
    for i in range(len(lines)):
        if lines[i].strip() == 'end':
            end_count += 1
    
    if end_count > 1:
        raise ValueError("NewPython v2 requires exactly one final 'end' line.")
    if end_count == 1 and lines[len(lines)-1].strip() != 'end':
        raise ValueError("The single 'end' marker must appear only at the end of the script.")
    
    cdef list converted = []
    cdef str line
    cdef object result
    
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

def convert_file_cython(path: Path) -> str:
    """Convert NewPython file with security validation (Cython version)."""
    validate_path(path)
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        raise ValueError("File encoding must be UTF-8")
    except OSError as e:
        raise ValueError(f"Cannot read file: {e}")
    
    validate_source(text)
    return parse_newpython_cython(text)

def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print('Usage: python newpython_parser_cython <source.newpy>')
        return 1
    source_path = Path(argv[0])
    try:
        result = convert_file_cython(source_path)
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
