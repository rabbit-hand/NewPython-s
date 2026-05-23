#!/usr/bin/env python3
"""Test all parser modules for functionality."""

import sys
from pathlib import Path

# Test source
TEST_SOURCE = '''def process items
    for item in range items
        if item % 2 == 0
            print [even] item
end'''

EXPECTED = '''def process(items):
    for item in range(items):
        if item % 2 == 0:
            print("even", item)'''

def test_python_original():
    """Test original Python module."""
    print("Testing Python original module...")
    try:
        from newpython_parser import parse_newpython
        result = parse_newpython(TEST_SOURCE)
        assert result == EXPECTED, f"Expected:\n{EXPECTED}\n\nGot:\n{result}"
        print("✓ Python original module works")
        return True
    except Exception as e:
        print(f"✗ Python original module failed: {e}")
        return False

def test_cython():
    """Test Cython module."""
    print("\nTesting Cython module...")
    try:
        from newpython_parser_cython import parse_newpython_cython
        result = parse_newpython_cython(TEST_SOURCE)
        assert result == EXPECTED, f"Expected:\n{EXPECTED}\n\nGot:\n{result}"
        print("✓ Cython module works")
        return True
    except Exception as e:
        print(f"✗ Cython module failed: {e}")
        return False

def test_fastest_wrapper():
    """Test fastest wrapper."""
    print("\nTesting fastest wrapper...")
    try:
        from newpython_parser_fastest import parse_newpython, get_parser_info
        result = parse_newpython(TEST_SOURCE)
        assert result == EXPECTED, f"Expected:\n{EXPECTED}\n\nGot:\n{result}"
        info = get_parser_info()
        print(f"✓ Fastest wrapper works ({info})")
        return True
    except Exception as e:
        print(f"✗ Fastest wrapper failed: {e}")
        return False

def test_batch_processing():
    """Test batch processing."""
    print("\nTesting batch processing...")
    try:
        # Create test files
        test_dir = Path("test_batch_verify")
        test_dir.mkdir(exist_ok=True)
        
        for i in range(5):
            test_file = test_dir / f"test{i}.newpy"
            test_file.write_text(TEST_SOURCE)
        
        # Run batch processing
        output_dir = Path("test_batch_output_verify")
        import subprocess
        result = subprocess.run(
            ["python3", "newpython_parser_batch_fast.py", str(test_dir), str(output_dir)],
            capture_output=True,
            text=True,
            cwd="/home/alex/デスクトップ/NewPython-1"
        )
        
        if result.returncode != 0:
            print(f"✗ Batch processing failed: {result.stderr}")
            return False
        
        # Verify output files
        for i in range(5):
            output_file = output_dir / f"test{i}.py"
            if not output_file.exists():
                print(f"✗ Output file {output_file} not found")
                return False
            content = output_file.read_text()
            assert content == EXPECTED, f"Output mismatch for test{i}"
        
        print("✓ Batch processing works")
        
        # Cleanup
        import shutil
        shutil.rmtree(test_dir)
        shutil.rmtree(output_dir)
        
        return True
    except Exception as e:
        print(f"✗ Batch processing failed: {e}")
        return False

def main():
    """Run all tests."""
    print("=" * 60)
    print("Testing All Parser Modules")
    print("=" * 60)
    
    results = []
    results.append(("Python original", test_python_original()))
    results.append(("Cython", test_cython()))
    results.append(("Fastest wrapper", test_fastest_wrapper()))
    results.append(("Batch processing", test_batch_processing()))
    
    print("\n" + "=" * 60)
    print("Test Results")
    print("=" * 60)
    
    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"{name}: {status}")
    
    all_passed = all(r[1] for r in results)
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ All tests passed!")
        return 0
    else:
        print("✗ Some tests failed")
        return 1

if __name__ == '__main__':
    sys.exit(main())
