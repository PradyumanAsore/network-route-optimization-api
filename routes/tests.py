from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Edge, Node, RouteHistory


class NetworkRouteOptimizationTests(APITestCase):
    def setUp(self):
        self.nodes_url = reverse('node-list-create')
        self.edges_url = reverse('edge-list-create')
        self.shortest_url = reverse('route-shortest')
        self.history_url = reverse('route-history')

    def test_create_node_success(self):
        response = self.client.post(self.nodes_url, {'name': 'ServerA'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'ServerA')
        self.assertIn('id', response.data)
        self.assertEqual(Node.objects.count(), 1)

    def test_create_duplicate_node_fails(self):
        Node.objects.create(name='ServerA')
        response = self.client.post(self.nodes_url, {'name': 'ServerA'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Node.objects.count(), 1)

    def test_create_node_blank_name_fails(self):
        response = self.client.post(self.nodes_url, {'name': '   '}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_edge_success(self):
        Node.objects.create(name='ServerA')
        Node.objects.create(name='ServerB')

        response = self.client.post(
            self.edges_url,
            {'source': 'ServerA', 'destination': 'ServerB', 'latency': 12.5},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['source'], 'ServerA')
        self.assertEqual(response.data['destination'], 'ServerB')
        self.assertEqual(response.data['latency'], 12.5)
        self.assertEqual(Edge.objects.count(), 1)

    def test_create_edge_invalid_latency_fails(self):
        Node.objects.create(name='ServerA')
        Node.objects.create(name='ServerB')

        for invalid_latency in [0, -5.0]:
            response = self.client.post(
                self.edges_url,
                {'source': 'ServerA', 'destination': 'ServerB', 'latency': invalid_latency},
                format='json',
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Edge.objects.count(), 0)

    def test_create_edge_nonexistent_nodes_fails(self):
        Node.objects.create(name='ServerA')
        response = self.client.post(
            self.edges_url,
            {'source': 'ServerA', 'destination': 'ServerZ', 'latency': 10.0},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Edge.objects.count(), 0)

    def test_create_duplicate_edge_fails(self):
        node_a = Node.objects.create(name='ServerA')
        node_b = Node.objects.create(name='ServerB')
        Edge.objects.create(source=node_a, destination=node_b, latency=10.0)

        response = self.client.post(
            self.edges_url,
            {'source': 'ServerA', 'destination': 'ServerB', 'latency': 15.0},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Edge.objects.count(), 1)

    def test_find_shortest_route_success(self):
        a = Node.objects.create(name='ServerA')
        b = Node.objects.create(name='ServerB')
        c = Node.objects.create(name='ServerC')
        d = Node.objects.create(name='ServerD')

        # Direct A -> D (30.0) vs A -> B -> D (12.5 + 10.9 = 23.4) vs A -> C -> D (5.0 + 25.0 = 30.0)
        Edge.objects.create(source=a, destination=d, latency=30.0)
        Edge.objects.create(source=a, destination=b, latency=12.5)
        Edge.objects.create(source=b, destination=d, latency=10.9)
        Edge.objects.create(source=a, destination=c, latency=5.0)
        Edge.objects.create(source=c, destination=d, latency=25.0)

        response = self.client.post(
            self.shortest_url,
            {'source': 'ServerA', 'destination': 'ServerD'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_latency'], 23.4)
        self.assertEqual(response.data['path'], ['ServerA', 'ServerB', 'ServerD'])

    def test_find_shortest_route_no_path_returns_404(self):
        a = Node.objects.create(name='ServerA')
        b = Node.objects.create(name='ServerB')
        Node.objects.create(name='ServerD')
        Edge.objects.create(source=a, destination=b, latency=10.0)

        # Also verifies directed behavior: B -> A does not exist
        response = self.client.post(
            self.shortest_url,
            {'source': 'ServerA', 'destination': 'ServerD'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            response.data['error'],
            'No path exists between ServerA and ServerD',
        )
        self.assertEqual(RouteHistory.objects.count(), 0)

    def test_find_shortest_route_nonexistent_node_returns_404(self):
        Node.objects.create(name='ServerA')
        response = self.client.post(
            self.shortest_url,
            {'source': 'ServerA', 'destination': 'MissingServer'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_route_history_is_saved_and_ordered(self):
        a = Node.objects.create(name='ServerA')
        b = Node.objects.create(name='ServerB')
        c = Node.objects.create(name='ServerC')
        Edge.objects.create(source=a, destination=b, latency=5.0)
        Edge.objects.create(source=b, destination=c, latency=7.5)

        self.client.post(self.shortest_url, {'source': 'ServerA', 'destination': 'ServerB'}, format='json')
        self.client.post(self.shortest_url, {'source': 'ServerA', 'destination': 'ServerC'}, format='json')

        self.assertEqual(RouteHistory.objects.count(), 2)
        response = self.client.get(self.history_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        # Most recent first
        self.assertEqual(response.data[0]['destination'], 'ServerC')
        self.assertEqual(response.data[1]['destination'], 'ServerB')

    def test_filter_route_history(self):
        a = Node.objects.create(name='ServerA')
        b = Node.objects.create(name='ServerB')
        c = Node.objects.create(name='ServerC')

        now = timezone.now()
        old_record = RouteHistory.objects.create(
            source=a, destination=b, total_latency=10.0, path=['ServerA', 'ServerB']
        )
        RouteHistory.objects.filter(pk=old_record.pk).update(created_at=now - timedelta(days=5))

        RouteHistory.objects.create(
            source=a, destination=c, total_latency=20.0, path=['ServerA', 'ServerC']
        )
        RouteHistory.objects.create(
            source=b, destination=c, total_latency=15.0, path=['ServerB', 'ServerC']
        )

        # Filter by source
        res_source = self.client.get(self.history_url, {'source': 'ServerA'})
        self.assertEqual(len(res_source.data), 2)

        # Filter by destination
        res_dest = self.client.get(self.history_url, {'destination': 'ServerC'})
        self.assertEqual(len(res_dest.data), 2)

        # Filter by limit
        res_limit = self.client.get(self.history_url, {'limit': 1})
        self.assertEqual(len(res_limit.data), 1)

        # Filter by date_from
        today_str = now.date().isoformat()
        res_date_from = self.client.get(self.history_url, {'date_from': today_str})
        self.assertEqual(len(res_date_from.data), 2)

        # Filter by date_to
        yesterday_str = (now - timedelta(days=1)).date().isoformat()
        res_date_to = self.client.get(self.history_url, {'date_to': yesterday_str})
        self.assertEqual(len(res_date_to.data), 1)
        self.assertEqual(res_date_to.data[0]['destination'], 'ServerB')

    def test_optional_list_and_delete_endpoints(self):
        a = Node.objects.create(name='ServerA')
        b = Node.objects.create(name='ServerB')
        edge = Edge.objects.create(source=a, destination=b, latency=10.0)

        # List nodes and edges
        self.assertEqual(len(self.client.get(self.nodes_url).data), 2)
        self.assertEqual(len(self.client.get(self.edges_url).data), 1)

        # Delete edge
        del_edge = self.client.delete(reverse('edge-delete', kwargs={'pk': edge.pk}))
        self.assertEqual(del_edge.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Edge.objects.count(), 0)

        # Recreate edge and delete node (should cascade)
        Edge.objects.create(source=a, destination=b, latency=10.0)
        del_node = self.client.delete(reverse('node-delete', kwargs={'pk': a.pk}))
        self.assertEqual(del_node.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Node.objects.count(), 1)
        self.assertEqual(Edge.objects.count(), 0)

    def test_api_documentation_endpoints(self):
        schema_res = self.client.get(reverse('schema'))
        self.assertEqual(schema_res.status_code, status.HTTP_200_OK)

        docs_res = self.client.get(reverse('swagger-ui'))
        self.assertEqual(docs_res.status_code, status.HTTP_200_OK)

    def test_whitespace_padded_duplicate_node_returns_400(self):
        Node.objects.create(name='ServerA')
        response = self.client.post(self.nodes_url, {'name': '  ServerA  '}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Node.objects.count(), 1)

    def test_shortest_route_same_source_and_destination(self):
        Node.objects.create(name='ServerA')
        response = self.client.post(
            self.shortest_url,
            {'source': 'ServerA', 'destination': 'ServerA'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_latency'], 0.0)
        self.assertEqual(response.data['path'], ['ServerA'])
        self.assertEqual(RouteHistory.objects.count(), 1)

    def test_shortest_route_handles_cycles_and_directed_reverse_edges(self):
        a = Node.objects.create(name='ServerA')
        b = Node.objects.create(name='ServerB')
        c = Node.objects.create(name='ServerC')

        # Directed cycle A <-> B and A -> B -> C
        Edge.objects.create(source=a, destination=b, latency=4.0)
        Edge.objects.create(source=b, destination=a, latency=2.0)
        Edge.objects.create(source=b, destination=c, latency=6.0)

        response = self.client.post(
            self.shortest_url,
            {'source': 'ServerA', 'destination': 'ServerC'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_latency'], 10.0)
        self.assertEqual(response.data['path'], ['ServerA', 'ServerB', 'ServerC'])

    def test_history_invalid_query_params_return_400(self):
        for bad_limit in ['0', '-2', 'abc']:
            res = self.client.get(self.history_url, {'limit': bad_limit})
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        res_from = self.client.get(self.history_url, {'date_from': 'invalid-date'})
        self.assertEqual(res_from.status_code, status.HTTP_400_BAD_REQUEST)

        res_to = self.client.get(self.history_url, {'date_to': '2026-99-99'})
        self.assertEqual(res_to.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_nonexistent_node_or_edge_returns_404(self):
        res_node = self.client.delete(reverse('node-delete', kwargs={'pk': 999}))
        self.assertEqual(res_node.status_code, status.HTTP_404_NOT_FOUND)

        res_edge = self.client.delete(reverse('edge-delete', kwargs={'pk': 999}))
        self.assertEqual(res_edge.status_code, status.HTTP_404_NOT_FOUND)

    def test_id_resets_to_1_after_deleting_all_nodes_and_edges(self):
        res_a = self.client.post(self.nodes_url, {'name': 'ServerA'}, format='json')
        res_b = self.client.post(self.nodes_url, {'name': 'ServerB'}, format='json')
        res_edge = self.client.post(
            self.edges_url,
            {'source': 'ServerA', 'destination': 'ServerB', 'latency': 5.0},
            format='json',
        )

        # Delete edge and all nodes
        self.client.delete(reverse('edge-delete', kwargs={'pk': res_edge.data['id']}))
        self.client.delete(reverse('node-delete', kwargs={'pk': res_a.data['id']}))
        self.client.delete(reverse('node-delete', kwargs={'pk': res_b.data['id']}))

        # Next created node and edge should start at id=1 again
        new_a = self.client.post(self.nodes_url, {'name': 'ServerX'}, format='json')
        new_b = self.client.post(self.nodes_url, {'name': 'ServerY'}, format='json')
        new_edge = self.client.post(
            self.edges_url,
            {'source': 'ServerX', 'destination': 'ServerY', 'latency': 3.0},
            format='json',
        )
        self.assertEqual(new_a.data['id'], 1)
        self.assertEqual(new_b.data['id'], 2)
        self.assertEqual(new_edge.data['id'], 1)
