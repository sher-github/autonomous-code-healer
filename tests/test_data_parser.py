import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from src.data_parser import get_user_name

def test_get_user_name_with_dict():
    data = {"name": "Alice", "age": 25}
    assert get_user_name(data) == "Alice"

def test_get_user_name_with_string():
    data_string = '{"name": "Bob", "age": 30}'
    assert get_user_name(data_string) == "Bob"