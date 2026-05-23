import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import cpu_count
import time

try:
    from newpython_parser_cython import parse_newpython_cython as parse_newpython
    PARSER_TYPE = "Cython (1.47x faster)"
except ImportError:
    from newpython_parser import parse_newpython
    PARSER_TYPE = "Python"

def process_file(input_path: Path, output_dir: Path):
    text = input_path.read_text(encoding='utf-8')
    result = parse_newpython(text)
    output_path = output_dir / input_path.with_suffix('.py').name
    output_path.write_text(result, encoding='utf-8')

def batch_convert(input_dir: str, output_dir: str):
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    newpy_files = [f for f in input_path.iterdir() if f.suffix == '.newpy']
    workers = cpu_count()
    
    print(f"Processing {len(newpy_files)} files with {workers} workers ({PARSER_TYPE})")
    start = time.time()
    
    with ProcessPoolExecutor(max_workers=workers) as executor:
        list(executor.map(process_file, newpy_files, [output_path] * len(newpy_files)))
    
    elapsed = time.time() - start
    print(f"Completed in {elapsed:.2f}s ({len(newpy_files)/elapsed:.1f} files/sec)")

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python3 newpython_parser_batch_fast.py <input_dir> <output_dir>")
        sys.exit(1)
    batch_convert(sys.argv[1], sys.argv[2])
