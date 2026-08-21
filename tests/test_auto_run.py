from pathlib import Path
from tools import write_file

def test_generated_python_is_cleaned_and_executed():
    name='_auto_verify_sample.py'
    fenced='''```python
# _auto_verify_sample.py

def add(a, b):
    return a + b

assert add(2, 3) == 5
print("AUTO_OK")
```'''
    result=write_file(name,fenced)
    assert 'AUTO-VERIFY PASS' in result, result
    content=Path(name).read_text(encoding='utf-8')
    assert not content.startswith('```python')
    assert 'assert add(2, 3) == 5' in content
    Path(name).unlink(missing_ok=True)
