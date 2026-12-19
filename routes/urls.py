from django.urls import path

from .views import (
    EdgeDeleteView,
    EdgeListCreateView,
    NodeDeleteView,
    NodeListCreateView,
    RouteHistoryListView,
    ShortestRouteView,
)

urlpatterns = [
    path('nodes', NodeListCreateView.as_view(), name='node-list-create'),
    path('nodes/<int:pk>', NodeDeleteView.as_view(), name='node-delete'),
    path('edges', EdgeListCreateView.as_view(), name='edge-list-create'),
    path('edges/<int:pk>', EdgeDeleteView.as_view(), name='edge-delete'),
    path('routes/shortest', ShortestRouteView.as_view(), name='route-shortest'),
    path('routes/history', RouteHistoryListView.as_view(), name='route-history'),
]
