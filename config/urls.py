"""Root URL configuration.

- /docs/        Swagger UI (interactive API demo)
- /redoc/       ReDoc API reference
- /api/schema/  Raw OpenAPI schema
- /api/...      REST API
- /admin/       Django admin
"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView


urlpatterns = [
    path('', RedirectView.as_view(url='/docs/', permanent=False)),
    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    path('api/', include('api.urls')),
]
