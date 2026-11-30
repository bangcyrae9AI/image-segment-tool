from django.urls import path, re_path
from django.views.static import serve

from django.contrib import admin

from django.conf import settings
from django.conf.urls import include
from django.conf.urls.static import static

from rest_framework.routers import DefaultRouter
import WebAnalyzer.views
from WebAnalyzer.views import ImageComparisonView

router = DefaultRouter()

router.register(r'image', WebAnalyzer.views.ImageViewSet)

urlpatterns = [
    # This distribution is for local/private-network operation (see docs/SERVER.md).
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    path('results/', ImageComparisonView.as_view(), name='results'),
    path('admin/', admin.site.urls),
    path('', include(router.urls)),
]
