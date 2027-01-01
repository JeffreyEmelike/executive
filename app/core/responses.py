from typing import Any

from fastapi.responses import JSONResponse


def success(data: Any = None, message: str = "OK") -> dict:
    return {"success": True, "data": data, "message": message}


def failure(status: int, code: str, message: str,
            details: list | None = None, headers: dict | None = None) -> JSONResponse:
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return JSONResponse({"success": False, "error": error},
                        status_code=status, headers=headers)