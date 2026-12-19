from django.urls import path
from dashboard import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/usage/", views.usage_api, name="usage-api"),
    path("api/summary/", views.summary_api, name="summary-api"),
]
