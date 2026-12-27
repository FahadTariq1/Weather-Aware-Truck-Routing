from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.response import Response


from .grid import weather_grid
from .geocoding import geocode
from .routing import analyze, routes


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


urlpatterns = [
    path("api/weather-grid/", weather_grid),
    path("api/trip-analysis/", analyze),
    path("api/routes/", routes),
    path("api/health/", health),
    path("api/geocode/", geocode),
]
