# safefood/urls.py
"""URL configuration for the SafeFood project.

All API endpoints live under the ``core`` app (see ``core/urls.py``).
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('core.urls', namespace='core')),
]
