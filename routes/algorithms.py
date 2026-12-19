import heapq
from collections import defaultdict

from .models import Edge


def find_shortest_path(source_name: str, destination_name: str):
    """
    Find the shortest path from source_name to destination_name using
    Dijkstra's algorithm on the directed network graph.

    Returns:
        tuple[float, list[str]] | None: (total_latency, path) if a path exists,
        or None if no path exists.
    """
    if source_name == destination_name:
        return 0.0, [source_name]

    graph = defaultdict(list)
    for edge in Edge.objects.select_related('source', 'destination').all():
        graph[edge.source.name].append((edge.destination.name, edge.latency))

    priority_queue = [(0.0, source_name, [source_name])]
    best_latencies = {source_name: 0.0}

    while priority_queue:
        current_latency, current_node, path = heapq.heappop(priority_queue)

        if current_node == destination_name:
            return round(current_latency, 10), path

        if current_latency > best_latencies.get(current_node, float('inf')):
            continue

        for neighbor, weight in graph.get(current_node, []):
            new_latency = current_latency + weight
            if new_latency < best_latencies.get(neighbor, float('inf')):
                best_latencies[neighbor] = new_latency
                heapq.heappush(priority_queue, (new_latency, neighbor, path + [neighbor]))

    return None
