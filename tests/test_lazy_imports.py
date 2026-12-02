"""Tests for the PEP 810 lazy imports used by py_dto.

Python 3.15 defers the imports listed in ``py_dto.__lazy_modules__`` until
first use. Older versions ignore ``__lazy_modules__`` and import eagerly.

Each check runs in a fresh interpreter, so modules already imported by the
test runner cannot affect the result.
"""

import os
import subprocess
import sys
import textwrap
import unittest

import py_dto

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAS_LAZY_IMPORTS = sys.version_info >= (3, 15)


def run_python(code, *interpreter_args, extra_env=None):
    env = {key: value for key, value in os.environ.items() if key != 'PYTHON_LAZY_IMPORTS'}
    env['PYTHONPATH'] = os.pathsep.join(filter(None, [PROJECT_ROOT, env.get('PYTHONPATH')]))
    env.update(extra_env or {})

    return subprocess.run(
        [sys.executable, *interpreter_args, '-c', textwrap.dedent(code)],
        capture_output=True,
        text=True,
        env=env,
        cwd=PROJECT_ROOT,
        check=False,
    )


class test_lazy_imports(unittest.TestCase):
    def assertSubprocessOk(self, result):
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

    def test_lazy_modules_declared(self):
        self.assertIn('runtype', py_dto.__lazy_modules__)
        self.assertIn('typing', py_dto.__lazy_modules__)

    @unittest.skipUnless(HAS_LAZY_IMPORTS, 'PEP 810 lazy imports require Python 3.15 or newer')
    def test_runtype_deferred_until_first_use(self):
        self.assertSubprocessOk(run_python('''
            import sys
            import py_dto

            assert 'runtype' not in sys.modules, 'runtype was imported eagerly'
            assert type(vars(py_dto)['isa']).__name__ == 'lazy_import'
            assert type(vars(py_dto)['ABC']).__name__ != 'lazy_import'

            class TestDTO(py_dto.DTO):
                name: str

            assert TestDTO({'name': 'John'}).name == 'John'
            assert 'runtype' in sys.modules, 'runtype was not imported on first use'

            try:
                TestDTO({'name': 42})
            except TypeError:
                pass
            else:
                raise AssertionError('TypeError not raised')
        '''))

    @unittest.skipUnless(HAS_LAZY_IMPORTS, 'PEP 810 lazy imports require Python 3.15 or newer')
    def test_typing_deferred_when_not_preloaded(self):
        self.assertSubprocessOk(run_python('''
            import sys

            if 'typing' not in sys.modules:
                import py_dto

                assert 'typing' not in sys.modules, 'typing was imported eagerly'
                assert type(vars(py_dto)['get_type_hints']).__name__ == 'lazy_import'

                class TestDTO(py_dto.DTO):
                    name: str

                assert TestDTO({'name': 'John'}).name == 'John'
                assert 'typing' in sys.modules
        '''))

    @unittest.skipUnless(HAS_LAZY_IMPORTS, 'PEP 810 lazy imports require Python 3.15 or newer')
    def test_lazy_imports_filter_forces_eager(self):
        self.assertSubprocessOk(run_python('''
            import sys

            sys.set_lazy_imports_filter(lambda *args: False)

            import py_dto

            assert 'runtype' in sys.modules, 'filter did not disable lazy imports'
            assert type(vars(py_dto)['isa']).__name__ != 'lazy_import'
        '''))

    @unittest.skipUnless(HAS_LAZY_IMPORTS, 'PEP 810 lazy imports require Python 3.15 or newer')
    def test_works_under_lazy_imports_all(self):
        result = run_python('''
            import sys
            from typing import Optional

            import py_dto

            assert sys.get_lazy_imports() == 'all'

            class TestDTO(py_dto.DTO):
                name: str
                nickname: Optional[str]
                tags: list[str]

            o = TestDTO({'name': 'John', 'nickname': None, 'tags': ['python']})
            assert (o.name, o.nickname, o.tags) == ('John', None, ['python'])
        ''', '-X', 'lazy_imports=all')

        self.assertSubprocessOk(result)

    @unittest.skipUnless(HAS_LAZY_IMPORTS, 'PEP 810 lazy imports require Python 3.15 or newer')
    def test_missing_dependency_fails_on_first_use(self):
        self.assertSubprocessOk(run_python('''
            import sys

            sys.modules['runtype'] = None

            import py_dto

            class TestDTO(py_dto.DTO):
                name: str

            try:
                TestDTO({'name': 'John'})
            except ImportError:
                pass
            else:
                raise AssertionError('ImportError not raised on first use')
        '''))

    @unittest.skipIf(HAS_LAZY_IMPORTS, 'Eager fallback only applies before Python 3.15')
    def test_eager_import_before_315(self):
        self.assertSubprocessOk(run_python('''
            import sys
            import py_dto

            assert 'runtype' in sys.modules, 'runtype should be imported eagerly'
            assert 'typing' in sys.modules, 'typing should be imported eagerly'
            assert callable(vars(py_dto)['isa'])
        '''))

    @unittest.skipIf(HAS_LAZY_IMPORTS, 'Eager fallback only applies before Python 3.15')
    def test_missing_dependency_fails_on_import_before_315(self):
        self.assertSubprocessOk(run_python('''
            import sys

            sys.modules['runtype'] = None

            try:
                import py_dto
            except ImportError:
                pass
            else:
                raise AssertionError('ImportError not raised on import')
        '''))


if __name__ == '__main__':
    unittest.main()
