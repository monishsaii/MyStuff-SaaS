from rest_framework import status
from rest_framework.response import Response

SERVICE_ERROR_STATUS = {
    "invalid_role": status.HTTP_400_BAD_REQUEST,
    "forbidden": status.HTTP_403_FORBIDDEN,
    "not_found": status.HTTP_404_NOT_FOUND,
    "conflict": status.HTTP_409_CONFLICT,
}


def service_error_response(result):
    """Turn a failed service result dict into a DRF error response."""
    code = result.get("code", "error")
    return Response(
        {"detail": result["message"], "code": code},
        status=SERVICE_ERROR_STATUS.get(code, status.HTTP_400_BAD_REQUEST),
    )
