from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("clinic.urls")),
]


def json_404(request, exception):
    return JsonResponse(
        {"error": {"code": "not_found", "message": "Endpoint not found."}}, status=404
    )


def json_500(request):
    return JsonResponse(
        {
            "error": {
                "code": "server_error",
                "message": "Something went wrong on our side.",
            }
        },
        status=500,
    )


handler404 = "config.urls.json_404"
handler500 = "config.urls.json_500"
