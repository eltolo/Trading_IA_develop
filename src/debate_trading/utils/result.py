from typing import Dict, Any, Optional

def ok_result(stdout: str = "", stderr: str = "", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "stdout": stdout,
        "stderr": stderr,
        "data": data or {}
    }

def err_result(stdout: str = "", stderr: str = "", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "stdout": stdout,
        "stderr": stderr,
        "data": data or {}
    }
