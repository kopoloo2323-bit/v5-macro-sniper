import os
import ast
import pytest
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def get_imports(filepath):
    with open(filepath, 'r', encoding='utf-8') as f: tree = ast.parse(f.read(), filename=filepath)
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names: imports.add(alias.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module: imports.add(node.module.split('.')[0])
    return imports

def check_layer_is_pure_math(layer_name):
    forbidden_modules = {'requests', 'aiohttp', 'urllib', 'urllib3', 'httpx', 'socket', 'pybit', 'websockets', 'http'}
    layer_dir = os.path.join(BASE_DIR, layer_name)
    if not os.path.exists(layer_dir): return 
    for root, _, files in os.walk(layer_dir):
        for file in files:
            if file.endswith('.py'):
                filepath = os.path.join(root, file)
                violations = get_imports(filepath).intersection(forbidden_modules)
                assert not violations, f"Architecture Violation in {filepath}: Found forbidden imports {violations}."

def test_strategy_layer_pure(): check_layer_is_pure_math('strategy')
def test_risk_layer_pure(): check_layer_is_pure_math('risk_management')
