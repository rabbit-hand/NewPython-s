import sys
from pathlib import Path
import os
from typing import Optional
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import cpu_count
import time

# Try to use Cython version for maximum speed
try:
    from newpython_parser_cython import parse_newpython_cython as parse_newpython
    PARSER_TYPE = "Cython (C-level, 1.47x faster)"
except ImportError:
    from newpython_parser import parse_newpython
    PARSER_TYPE = "Python (original)"

# Security constants
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_LINE_LENGTH = 10000
ALLOWED_EXTENSIONS = {'.newpy', '.py', '.txt'}


def validate_path(path: Path) -> bool:
    if not path.exists():
        return False
    if not path.is_file():
        return False
    if path.suffix not in ALLOWED_EXTENSIONS:
        return False
    return True


def process_file(input_path: Path, output_dir: Path) -> tuple[Path, bool, str]:
    try:
        if not validate_path(input_path):
            return input_path, False, "Invalid file"
        
        text = input_path.read_text(encoding='utf-8')
        result = parse_newpython(text)
        
        output_path = output_dir / input_path.with_suffix('.py').name
        output_path.write_text(result, encoding='utf-8')
        
        return input_path, True, ""
    except Exception as e:
        return input_path, False, str(e)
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


def convert_def(line: str) -> str:
    match = DEF_RE.match(line)
    if not match:
        return line
    name, params = match.groups()
    params = ', '.join(params.split()) if params else ''
    return f"def {name}({params}):"


def convert_class(line: str) -> str:
    match = CLASS_RE.match(line)
    if not match:
        return line
    name, bases = match.groups()
    if not bases:
        return f"class {name}():"
    bases = ', '.join(bases.split())
    return f"class {name}({bases}):"


def convert_block_header(line: str) -> str:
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


def convert_simple_call(expr: str) -> str:
    if SIMPLE_CALL_RE.search(expr):
        return expr
    tokens = expr.split()
    if len(tokens) <= 1:
        return expr
    target = tokens[0]
    if not IDENTIFIER_RE.match(target):
        return expr
    return f"{target}({', '.join(tokens[1:])})"


def convert_assignment_or_expression(line: str) -> str:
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


def convert_line(line: str) -> str | None:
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


def parse_newpython(source: str) -> str:
    lines = source.splitlines()
    end_lines = [line for line in lines if line.strip() == 'end']
    if len(end_lines) > 1:
        raise ValueError("NewPython v2 requires exactly one final 'end' line.")
    if end_lines and lines and lines[-1].strip() != 'end':
        raise ValueError("The single 'end' marker must appear only at the end of the script.")
    converted = []
    for line in lines:
        result = convert_line(line)
        if result is None:
            continue
        converted.append(result)
    return '\n'.join(converted)


def validate_path(path: Path) -> None:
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
    if not source:
        raise ValueError("Source code is empty")
    
    lines = source.splitlines()
    if len(lines) > 100000:
        raise ValueError(f"Too many lines: {len(lines)} (max: 100000)")
    
    for i, line in enumerate(lines, 1):
        if len(line) > MAX_LINE_LENGTH:
            raise ValueError(f"Line {i} too long: {len(line)} characters (max: {MAX_LINE_LENGTH})")


def convert_file(path: Path) -> str:
    validate_path(path)
    try:
        text = path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        raise ValueError("File encoding must be UTF-8")
    except OSError as e:
        raise ValueError(f"Cannot read file: {e}")
    
    validate_source(text)
    return parse_newpython(text)


def process_file(args):
    """Worker function for multiprocessing."""
    file_path, output_dir = args
    try:
        path = Path(file_path)
        result = convert_file(path)
        
        if output_dir:
            output_path = Path(output_dir) / (path.stem + '.py')
            output_path.write_text(result, encoding='utf-8')
            return (str(file_path), str(output_path), None)
        else:
            return (str(file_path), result, None)
    except Exception as e:
        return (str(file_path), None, str(e))


def convert_files_batch(file_paths, output_dir=None, max_workers=None):
    """
    Convert multiple NewPython files in parallel using multiprocessing.
    
    Args:
        file_paths: List of file paths to convert
        output_dir: Optional directory to save output files
        max_workers: Maximum number of worker processes (default: cpu_count)
    
    Returns:
        List of tuples (input_path, output_path/error, error_message)
    """
    if max_workers is None:
        max_workers = cpu_count()
    
    results = []
    args_list = [(fp, output_dir) for fp in file_paths]
    
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_file, args): args[0] for args in args_list}
        
        for future in as_completed(futures):
            file_path = futures[future]
            try:
                result = future.result()
                results.append(result)
                if result[2] is None:
                    print(f"✓ Converted: {file_path}")
                else:
                    print(f"✗ Error: {file_path} - {result[2]}")
            except Exception as e:
                results.append((file_path, None, str(e)))
                print(f"✗ Error: {file_path} - {e}")
    
    return results


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    
    if not argv:
        print('Usage: python newpython_parser_batch.py <source.newpy> [source2.newpy ...] [--output-dir DIR]')
        print('       python newpython_parser_batch.py --dir <directory> [--output-dir DIR]')
        return 1
    
    # Check for directory mode
    if '--dir' in argv:
        dir_idx = argv.index('--dir')
        if dir_idx + 1 >= len(argv):
            print("Error: --dir requires a directory argument")
            return 1
        
        source_dir = Path(argv[dir_idx + 1])
        if not source_dir.is_dir():
            print(f"Error: {source_dir} is not a directory")
            return 1
        
        # Find all .newpy files
        file_paths = list(source_dir.glob('**/*.newpy'))
        if not file_paths:
            print(f"No .newpy files found in {source_dir}")
            return 1
        
        # Remove --dir and its argument from argv
        argv = argv[:dir_idx] + argv[dir_idx + 2:]
    else:
        file_paths = [Path(p) for p in argv if not p.startswith('--')]
    
    # Check for output directory
    output_dir = None
    if '--output-dir' in argv:
        out_idx = argv.index('--output-dir')
        if out_idx + 1 < len(argv):
            output_dir = argv[out_idx + 1]
            Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    print(f"Converting {len(file_paths)} files using {cpu_count()} workers...")
    start_time = time.time()
    
    results = convert_files_batch(file_paths, output_dir)
    
    elapsed = time.time() - start_time
    successful = sum(1 for r in results if r[2] is None)
    failed = len(results) - successful
    
    print(f"\nCompleted: {successful} succeeded, {failed} failed in {elapsed:.2f}s")
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
