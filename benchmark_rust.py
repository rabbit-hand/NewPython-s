import subprocess
import time
import tempfile
from pathlib import Path

# Test source
TEST_SOURCE = '''def process items
    for item in range items
        if item % 2 == 0
            print [even] item
        else
            print [odd] item
end'''

LARGE_TEST = '''
def calculate n
    result = 0
    for i in range n
        result = result + i
        if i % 10 == 0
            print [progress] i
end
'''

def benchmark_python(source: str, iterations: int) -> tuple[float, str]:
    """Benchmark Python parser."""
    from newpython_parser import parse_newpython
    
    # Warm-up
    for _ in range(5):
        parse_newpython(source)
    
    # Actual benchmark
    start = time.time()
    for _ in range(iterations):
        result = parse_newpython(source)
    elapsed = time.time() - start
    
    return elapsed, result

def benchmark_rust(source: str, iterations: int) -> tuple[float, str]:
    """Benchmark Rust parser."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.newpy', delete=False) as f:
        f.write(source)
        temp_path = f.name
    
    try:
        # Warm-up
        for _ in range(5):
            subprocess.run(
                ['./newpython_parser_rust/target/release/newpython_parser_rust', temp_path],
                capture_output=True,
                cwd='/home/alex/デスクトップ/NewPython-1'
            )
        
        # Actual benchmark
        start = time.time()
        for _ in range(iterations):
            result = subprocess.run(
                ['./newpython_parser_rust/target/release/newpython_parser_rust', temp_path],
                capture_output=True,
                text=True,
                cwd='/home/alex/デスクトップ/NewPython-1'
            )
        elapsed = time.time() - start
        
        return elapsed, result.stdout.strip()
    finally:
        Path(temp_path).unlink()

def run_benchmarks():
    print("=" * 60)
    print("NewPython Parser Benchmark - Rust vs Python")
    print("=" * 60)
    
    test_cases = [
        ("Small test", TEST_SOURCE, 1000),
        ("Large test", LARGE_TEST, 100),
    ]
    
    for test_name, source, iterations in test_cases:
        print(f"\n{test_name} ({len(source)} chars, {iterations} iterations)")
        print("-" * 60)
        
        # Python benchmark
        try:
            py_time, py_result = benchmark_python(source, iterations)
            print(f"Python: {py_time:.4f}s ({iterations/py_time:.0f} ops/sec)")
        except Exception as e:
            print(f"Python: ERROR - {e}")
            py_time, py_result = float('inf'), None
        
        # Rust benchmark
        try:
            rust_time, rust_result = benchmark_rust(source, iterations)
            print(f"Rust:   {rust_time:.4f}s ({iterations/rust_time:.0f} ops/sec)")
        except Exception as e:
            print(f"Rust:   ERROR - {e}")
            rust_time, rust_result = float('inf'), None
        
        # Verify output
        if py_result and rust_result and py_result == rust_result:
            print("✓ Output matches")
        elif py_result and rust_result:
            print("✗ WARNING: Output differs!")
        
        # Calculate speedup
        if py_time != float('inf') and rust_time != float('inf'):
            speedup = py_time / rust_time
            print(f"Speedup: {speedup:.2f}x")

if __name__ == '__main__':
    run_benchmarks()
