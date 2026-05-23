from setuptools import setup, Extension
from Cython.Build import cythonize

ext_modules = [
    Extension(
        "newpython_parser_cython",
        ["newpython_parser_cython.pyx"],
        extra_compile_args=['-O3', '-march=native', '-ffast-math', '-flto', '-funroll-loops'],
        extra_link_args=['-O3', '-flto'],
    ),
]

setup(
    name="newpython_parser_cython",
    ext_modules=cythonize(
        ext_modules,
        compiler_directives={
            'language_level': "3",
            'boundscheck': False,
            'wraparound': False,
            'initializedcheck': False,
            'cdivision': True,
            'infer_types': True,
            'embedsignature': False,
        }
    ),
    zip_safe=False,
)
