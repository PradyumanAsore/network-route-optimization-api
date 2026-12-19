from django.db import models


class Node(models.Model):
    """Represents a network node (e.g., a server or router)."""

    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return str(self.name)


class Edge(models.Model):
    """Represents a directed link between two nodes with a latency weight."""

    source = models.ForeignKey(
        Node,
        on_delete=models.CASCADE,
        related_name='outgoing_edges',
    )
    destination = models.ForeignKey(
        Node,
        on_delete=models.CASCADE,
        related_name='incoming_edges',
    )
    latency = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['source', 'destination'],
                name='unique_edge_source_destination',
            )
        ]

    def __str__(self):
        return f'{self.source.name} -> {self.destination.name} ({self.latency})'


class RouteHistory(models.Model):
    """Stores successful shortest-route query results."""

    source = models.ForeignKey(
        Node,
        on_delete=models.CASCADE,
        related_name='route_histories_as_source',
    )
    destination = models.ForeignKey(
        Node,
        on_delete=models.CASCADE,
        related_name='route_histories_as_destination',
    )
    total_latency = models.FloatField()
    path = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.source.name} -> {self.destination.name}: {self.total_latency}'
