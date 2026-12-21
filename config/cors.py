from django.conf import settings
from django.utils.cache import patch_vary_headers


class DevCorsMiddleware:
    allowed_origin_prefixes = (
        "http://localhost:",
        "http://127.0.0.1:",
        "http://0.0.0.0:",
        "http://10.",
        "http://172.",
        "http://192.168.",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        origin = request.headers.get("Origin")

        if origin and origin.startswith(self.allowed_origin_prefixes):
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Credentials"] = "true"
            response["Access-Control-Allow-Headers"] = (
                "accept, authorization, content-type, origin, x-csrftoken"
            )
            response["Access-Control-Allow-Methods"] = (
                "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            )

        return response


class ProductionCorsMiddleware:
    """Allow only explicitly configured browser origins in production."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        origin = request.headers.get("Origin")
        allowed = getattr(settings, "CORS_ALLOWED_ORIGINS", ())

        if origin and origin in allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Credentials"] = "true"
            response["Access-Control-Allow-Headers"] = (
                "accept, authorization, content-type, origin, x-csrftoken"
            )
            response["Access-Control-Allow-Methods"] = (
                "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            )
            response["Access-Control-Max-Age"] = "600"
            patch_vary_headers(response, ("Origin",))

        return response
