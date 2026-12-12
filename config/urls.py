"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from authentication.admin_login import throttled_admin_login

urlpatterns = [
    path(f'{settings.ADMIN_URL_PATH}login/', throttled_admin_login),
    path(settings.ADMIN_URL_PATH, admin.site.urls),
    path('api/auth/', include('authentication.urls')),
    path('api/', include('problems.urls')),
    path('api/', include('uploader.urls')),
    path('api/users/', include('users.urls')),
    path('api/daily-tasks/', include('daily_tasks.urls')),
    path('api/schema', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger'),
]
