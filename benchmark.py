import time
import sys
from pathlib import Path
from newpython_parser import parse_newpython as parse_original
from newpython_parser_opt import parse_newpython as parse_opt

# Try to import Cython version if available
try:
    from newpython_parser_cython import parse_newpython_cython as parse_cython
    CYTHON_AVAILABLE = True
except ImportError:
    CYTHON_AVAILABLE = False
    print("Warning: Cython version not available. Run 'pip install -r requirements_opt.txt && python3 setup.py build_ext --inplace' to build it.")

# Test cases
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

def benchmark_parser(parser_func, source, name, iterations=100):
    """Benchmark a parser function."""
    # Warm-up
    for _ in range(5):
        parser_func(source)
    
    # Actual benchmark
    start = time.time()
    for _ in range(iterations):
        result = parser_func(source)
    elapsed = time.time() - start
    
    return elapsed, result

def run_benchmarks():
    """Run all benchmarks."""
    print("=" * 60)
    print("NewPython Parser Benchmark")
    print("=" * 60)
    
    parsers = [
        ("Original (regex-based)", parse_original),
        ("Optimized (string-based)", parse_opt),
    ]
    
    if CYTHON_AVAILABLE:
        parsers.append(("Cython (C-level)", parse_cython))
    
    test_cases = [
        ("Small test", TEST_SOURCE, 1000),
        ("Large test", LARGE_TEST, 100),
    ]
    
    for test_name, source, iterations in test_cases:
        print(f"\n{test_name} ({len(source)} chars, {iterations} iterations)")
        print("-" * 60)
        
        results = []
        for parser_name, parser_func in parsers:
            try:
                elapsed, result = benchmark_parser(parser_func, source, parser_name, iterations)
                results.append((parser_name, elapsed, result))
                print(f"{parser_name:30s}: {elapsed:.4f}s ({iterations/elapsed:.0f} ops/sec)")
            except Exception as e:
                print(f"{parser_name:30s}: ERROR - {e}")
                results.append((parser_name, float('inf'), None))
        
        # Verify all parsers produce the same output
        if len(results) >= 2 and all(r[2] is not None for r in results):
            first_result = results[0][2]
            all_same = all(r[2] == first_result for r in results)
            if all_same:
                print("✓ All parsers produce identical output")
            else:
                print("✗ WARNING: Parsers produce different output!")
    
    # Calculate speedup
    if len(results) >= 2 and results[0][2] is not None and results[1][2] is not None:
        original_time = results[0][1]
        opt_time = results[1][1]
        speedup = original_time / opt_time
        print(f"\nSpeedup: {speedup:.2f}x faster")
        
        if CYTHON_AVAILABLE and len(results) >= 3:
            cython_time = results[2][1]
            cython_speedup = original_time / cython_time
            print(f"Cython speedup: {cython_speedup:.2f}x faster")

if __name__ == '__main__':
    run_benchmarks()
