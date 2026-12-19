from datetime import datetime, time

from django.db import connection
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .algorithms import find_shortest_path
from .models import Edge, Node, RouteHistory
from .serializers import (
    EdgeSerializer,
    NodeSerializer,
    RouteHistorySerializer,
    ShortestRouteRequestSerializer,
    ShortestRouteResponseSerializer,
)


def _reset_sqlite_sequence_if_empty(*models):
    """Reset SQLite AUTOINCREMENT sequence to 1 when a model's table is empty."""
    if connection.vendor != 'sqlite':
        return
    with connection.cursor() as cursor:
        for model in models:
            if not model.objects.exists():
                cursor.execute(
                    'DELETE FROM sqlite_sequence WHERE name = %s',
                    [model._meta.db_table],
                )


class NodeListCreateView(generics.ListCreateAPIView):
    """GET /nodes -> list all nodes; POST /nodes -> create a new node."""

    queryset = Node.objects.all().order_by('id')
    serializer_class = NodeSerializer


class NodeDeleteView(generics.DestroyAPIView):
    """DELETE /nodes/{id} -> delete a node and cascade to related edges/history."""

    queryset = Node.objects.all()
    serializer_class = NodeSerializer

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        _reset_sqlite_sequence_if_empty(Node, Edge, RouteHistory)


class EdgeListCreateView(generics.ListCreateAPIView):
    """GET /edges -> list all edges; POST /edges -> create a new edge."""

    queryset = Edge.objects.select_related('source', 'destination').all().order_by('id')
    serializer_class = EdgeSerializer


class EdgeDeleteView(generics.DestroyAPIView):
    """DELETE /edges/{id} -> delete an edge."""

    queryset = Edge.objects.all()
    serializer_class = EdgeSerializer

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        _reset_sqlite_sequence_if_empty(Edge)


class ShortestRouteView(APIView):
    """POST /routes/shortest -> compute shortest path using Dijkstra and log history."""

    @extend_schema(
        request=ShortestRouteRequestSerializer,
        responses={200: ShortestRouteResponseSerializer},
        summary='Compute shortest route',
        description="Compute the minimum-latency path between two nodes using Dijkstra's algorithm.",
    )
    def post(self, request):
        serializer = ShortestRouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        source_name = serializer.validated_data['source']
        destination_name = serializer.validated_data['destination']

        try:
            source_node = Node.objects.get(name=source_name)
        except Node.DoesNotExist:
            return Response(
                {'error': f"Source node '{source_name}' does not exist"},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            destination_node = Node.objects.get(name=destination_name)
        except Node.DoesNotExist:
            return Response(
                {'error': f"Destination node '{destination_name}' does not exist"},
                status=status.HTTP_404_NOT_FOUND,
            )

        result = find_shortest_path(source_node.name, destination_node.name)
        if result is None:
            return Response(
                {'error': f'No path exists between {source_node.name} and {destination_node.name}'},
                status=status.HTTP_404_NOT_FOUND,
            )

        total_latency, path = result
        RouteHistory.objects.create(
            source=source_node,
            destination=destination_node,
            total_latency=total_latency,
            path=path,
        )

        return Response(
            {'total_latency': total_latency, 'path': path},
            status=status.HTTP_200_OK,
        )


def _parse_date_bound(value: str, is_end: bool = False):
    """Parse a YYYY-MM-DD date or ISO 8601 datetime into a timezone-aware datetime."""
    try:
        parsed_dt = parse_datetime(value)
    except ValueError:
        parsed_dt = None

    if parsed_dt is not None:
        return timezone.make_aware(parsed_dt) if timezone.is_naive(parsed_dt) else parsed_dt

    try:
        parsed_d = parse_date(value)
    except ValueError:
        parsed_d = None

    if parsed_d is not None:
        boundary_time = time.max if is_end else time.min
        return timezone.make_aware(datetime.combine(parsed_d, boundary_time))

    return None


class RouteHistoryListView(APIView):
    """GET /routes/history -> list route query history with optional filters."""

    @extend_schema(
        parameters=[
            OpenApiParameter('source', OpenApiTypes.STR, description='Filter by source node name'),
            OpenApiParameter('destination', OpenApiTypes.STR, description='Filter by destination node name'),
            OpenApiParameter('limit', OpenApiTypes.INT, description='Maximum number of records to return'),
            OpenApiParameter('date_from', OpenApiTypes.STR, description='Filter records from date (YYYY-MM-DD or ISO 8601)'),
            OpenApiParameter('date_to', OpenApiTypes.STR, description='Filter records up to date (YYYY-MM-DD or ISO 8601)'),
        ],
        responses={200: RouteHistorySerializer(many=True)},
        summary='List route query history',
        description='Retrieve past shortest-route queries in descending order of creation time.',
    )
    def get(self, request):
        queryset = RouteHistory.objects.select_related('source', 'destination').all()

        source = request.query_params.get('source')
        if source:
            queryset = queryset.filter(source__name=source)

        destination = request.query_params.get('destination')
        if destination:
            queryset = queryset.filter(destination__name=destination)

        date_from = request.query_params.get('date_from')
        if date_from:
            start_dt = _parse_date_bound(date_from, is_end=False)
            if start_dt is None:
                return Response(
                    {'error': 'Invalid date_from format. Use YYYY-MM-DD or ISO 8601 datetime.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(created_at__gte=start_dt)

        date_to = request.query_params.get('date_to')
        if date_to:
            end_dt = _parse_date_bound(date_to, is_end=True)
            if end_dt is None:
                return Response(
                    {'error': 'Invalid date_to format. Use YYYY-MM-DD or ISO 8601 datetime.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(created_at__lte=end_dt)

        limit = request.query_params.get('limit')
        if limit is not None:
            try:
                limit_val = int(limit)
                if limit_val <= 0:
                    raise ValueError
            except ValueError:
                return Response(
                    {'error': 'limit must be a positive integer.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset[:limit_val]

        serializer = RouteHistorySerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
