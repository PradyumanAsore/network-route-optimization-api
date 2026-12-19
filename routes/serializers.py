import math

from rest_framework import serializers

from .models import Edge, Node, RouteHistory


class NodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Node
        fields = ['id', 'name']

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Node name cannot be blank.')
        if Node.objects.filter(name=cleaned).exists():
            raise serializers.ValidationError('A node with this name already exists.')
        return cleaned


class EdgeSerializer(serializers.ModelSerializer):
    source = serializers.SlugRelatedField(
        slug_field='name',
        queryset=Node.objects.all(),
    )
    destination = serializers.SlugRelatedField(
        slug_field='name',
        queryset=Node.objects.all(),
    )

    class Meta:
        model = Edge
        fields = ['id', 'source', 'destination', 'latency']

    def validate_latency(self, value):
        if not math.isfinite(value) or value <= 0:
            raise serializers.ValidationError('Latency must be a finite number greater than zero.')
        return value

    def validate(self, attrs):
        source = attrs.get('source')
        destination = attrs.get('destination')
        if Edge.objects.filter(source=source, destination=destination).exists():
            raise serializers.ValidationError(
                f'An edge from {source.name} to {destination.name} already exists.'
            )
        return attrs


class ShortestRouteRequestSerializer(serializers.Serializer):
    source = serializers.CharField()
    destination = serializers.CharField()

    def validate_source(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Source node name cannot be blank.')
        return cleaned

    def validate_destination(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Destination node name cannot be blank.')
        return cleaned


class ShortestRouteResponseSerializer(serializers.Serializer):
    total_latency = serializers.FloatField()
    path = serializers.ListField(child=serializers.CharField())


class RouteHistorySerializer(serializers.ModelSerializer):
    source = serializers.CharField(source='source.name', read_only=True)
    destination = serializers.CharField(source='destination.name', read_only=True)

    class Meta:
        model = RouteHistory
        fields = ['id', 'source', 'destination', 'total_latency', 'path', 'created_at']
