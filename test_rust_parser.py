import subprocess
import sys
import tempfile
from pathlib import Path

test_cases = [
    {
        'name': 'single end nested blocks',
        'source': '''if x > 0
    if y > 0
        print [ok]
end''',
        'expected': '''if x > 0:
    if y > 0:
        print("ok")''',
    },
    {
        'name': 'function definition and loop',
        'source': '''def process items
    for item in range items
        if item % 2 == 0
            print [even] item
end''',
        'expected': '''def process(items):
    for item in range(items):
        if item % 2 == 0:
            print("even", item)''',
    },
    {
        'name': 'class with one final end',
        'source': '''class Calculator
    def add self value
        return self.result + value
end''',
        'expected': '''class Calculator():
    def add(self, value):
        return self.result + value''',
    },
    {
        'name': 'lambda and bracket string',
        'source': '''square = lambda x x * x
print [result] square 5
end''',
        'expected': '''square = lambda x: x * x
print("result", square(5))''',
    },
]

def run_rust_parser(source: str) -> str:
    """Run Rust parser with given source."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.newpy', delete=False) as f:
        f.write(source)
        temp_path = f.name
    
    try:
        result = subprocess.run(
            ['./newpython_parser_rust/target/release/newpython_parser_rust', temp_path],
            capture_output=True,
            text=True,
            cwd='/home/alex/デスクトップ/NewPython-1'
        )
        if result.returncode != 0:
            raise RuntimeError(f"Rust parser error: {result.stderr}")
        return result.stdout.strip()
    finally:
        Path(temp_path).unlink()

def run_tests():
    passed = 0
    total = len(test_cases)
    
    for case in test_cases:
        try:
            actual = run_rust_parser(case['source'])
            if actual == case['expected']:
                print(f"PASS: {case['name']}")
                passed += 1
            else:
                print(f"FAIL: {case['name']}")
                print('EXPECTED:')
                print(case['expected'])
                print('ACTUAL:')
                print(actual)
                print('-' * 40)
        except Exception as e:
            print(f"ERROR: {case['name']} - {e}")
            print('-' * 40)
    
    print(f"\n{passed}/{total} tests passed.")
    return 0 if passed == total else 1

if __name__ == '__main__':
    sys.exit(run_tests())
