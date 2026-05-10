import os
import pytest
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def test_mandatory_directories_exist():
    required_dirs = ['data_providers', 'strategy', 'risk_management', 'execution', 'portfolio', 'tests', 'infrastructure']
    for d in required_dirs: assert os.path.isdir(os.path.join(BASE_DIR, d))

def test_no_root_directory_littering():
    allowed_root_py_files = {'orchestrator.py'}
    root_files = [f for f in os.listdir(BASE_DIR) if os.path.isfile(os.path.join(BASE_DIR, f))]
    root_py_files = [f for f in root_files if f.endswith('.py')]
    for py_file in root_py_files: assert py_file in allowed_root_py_files

def test_no_unauthorized_root_folders():
    allowed_folders = {'data_providers', 'strategy', 'risk_management', 'execution', 'portfolio', 'tests', 'infrastructure', '__pycache__', '.pytest_cache'}
    root_dirs = [d for d in os.listdir(BASE_DIR) if os.path.isdir(os.path.join(BASE_DIR, d))]
    for d in root_dirs: assert d in allowed_folders
