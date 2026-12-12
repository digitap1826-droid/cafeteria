from django.contrib import admin
from django.contrib.auth.views import PasswordResetView
from django.urls import path, include
from shop import views as v

urlpatterns = [
    path("photo/<int:pk>/", v.photo),
    path("webhook/", v.webhook),
    path("", v.home),
    path("admin/", v.home, {"staff": True}),
    path("api/", v.api),
    path("staff/", v.api, {"staff": True}),
    path("qr/<str:kind>/<int:pk>/", v.qr),
    path(
        "manage/password_reset/",
        PasswordResetView.as_view(),
        name="admin_password_reset",
    ),
    path("accounts/", include("django.contrib.auth.urls")),
    path("manage/", admin.site.urls),
]
