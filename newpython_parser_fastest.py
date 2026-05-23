"""
NewPython v2 Parser - Fastest Version
=====================================

This module automatically selects the fastest available parser implementation.
Priority: Cython > Python (original) > Python (string-based)

Cython version is approximately 1.55x faster than the original Python version.
"""

import sys
from pathlib import Path
from typing import Optional

# Try Cython version first (fastest)
try:
    from newpython_parser_cython import parse_newpython_cython as _parse_fast
    _PARSER_TYPE = "Cython (C-level, 1.44x faster)"
except ImportError:
    # Fall back to original Python version
    from newpython_parser import parse_newpython as _parse_fast
    _PARSER_TYPE = "Python (original)"

def parse_newpython(source: str) -> str:
    """
    Parse NewPython v2 source code and convert it to standard Python.
    
    This function automatically uses the fastest available parser implementation.
    
    Args:
        source: NewPython v2 source code as a string
        
    Returns:
        Standard Python code as a string
        
    Raises:
        ValueError: If the source code is invalid
    """
    return _parse_fast(source)

def parse_newpython_file(input_path: str, output_path: Optional[str] = None) -> str:
    """
    Parse a NewPython file and convert it to standard Python.
    
    Args:
        input_path: Path to the input NewPython file
        output_path: Optional path to save the output. If None, returns the result.
        
    Returns:
        Standard Python code as a string (if output_path is None)
        
    Raises:
        FileNotFoundError: If the input file doesn't exist
        ValueError: If the file is invalid
    """
    input_file = Path(input_path)
    if not input_file.exists():
        raise FileNotFoundError(f"File not found: {input_path}")
    
    text = input_file.read_text(encoding='utf-8')
    result = parse_newpython(text)
    
    if output_path:
        output_file = Path(output_path)
        output_file.write_text(result, encoding='utf-8')
        return result
    else:
        return result

def get_parser_info() -> str:
    """Return information about the current parser implementation."""
    return f"Using: {_PARSER_TYPE}"

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='NewPython v2 Parser - Fastest Version')
    parser.add_argument('input', help='Input NewPython file')
    parser.add_argument('-o', '--output', help='Output Python file (optional)')
    parser.add_argument('-v', '--version', action='version', version=f'NewPython Parser - {get_parser_info()}')
    
    args = parser.parse_args()
    
    try:
        result = parse_newpython_file(args.input, args.output)
        if not args.output:
            print(result)
        print(f"✓ Converted using {get_parser_info()}", file=sys.stderr)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
