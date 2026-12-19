# Network Route Optimization API

A simple REST API built with Python, Django, and Django REST Framework for modeling a directed network graph of nodes and weighted edges, computing the lowest-latency shortest path using Dijkstra's algorithm, and recording route query history.

## Technology Stack

- **Language:** Python 3.13
- **Framework:** Django 6.1, Django REST Framework 3.18
- **Database:** SQLite (default local Django configuration)

## Project Structure

```text
network_optimizer/
├── manage.py
├── requirements.txt
├── README.md
├── network_optimizer/
│   ├── settings.py
│   └── urls.py
└── routes/
    ├── algorithms.py
    ├── models.py
    ├── serializers.py
    ├── tests.py
    ├── urls.py
    └── views.py
```

## Installation

1. Clone the repository:

```bash
git clone https://github.com/PradyumanAsore/network-route-optimization-api.git
cd network-route-optimization-api
```

2. Create and activate a virtual environment:

```bash
python -m venv .venv
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

3. Navigate into the project directory and install dependencies:

```bash
cd network_optimizer
pip install -r requirements.txt
```

## Database Migrations

Run migrations to create the SQLite database tables:

```bash
python manage.py makemigrations
python manage.py migrate
```

## Running the Server

Start the Django development server:

```bash
python manage.py runserver
```

The API will be available at `http://127.0.0.1:8000`.

### Interactive API Docs

Once the server is running, interactive OpenAPI documentation is available at:

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **OpenAPI Schema (YAML/JSON):** `http://127.0.0.1:8000/schema`

## Running Tests

```bash
python manage.py test
```

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/nodes` | Create a network node |
| `GET` | `/nodes` | List all nodes |
| `DELETE` | `/nodes/{id}` | Delete a node (cascades to edges and history) |
| `POST` | `/edges` | Create a directed edge between two nodes |
| `GET` | `/edges` | List all edges |
| `DELETE` | `/edges/{id}` | Delete an edge |
| `POST` | `/routes/shortest` | Compute the shortest route using Dijkstra's algorithm |
| `GET` | `/routes/history` | List past shortest-route queries with optional filters |

---

### 1. Add Node — `POST /nodes`

**Request**
```json
{
  "name": "ServerA"
}
```

**Response (`201 Created`)**
```json
{
  "id": 1,
  "name": "ServerA"
}
```

**curl**
```bash
curl -X POST http://127.0.0.1:8000/nodes \
  -H "Content-Type: application/json" \
  -d '{"name": "ServerA"}'
```

---

### 2. Add Edge — `POST /edges`

**Request**
```json
{
  "source": "ServerA",
  "destination": "ServerB",
  "latency": 12.5
}
```

**Response (`201 Created`)**
```json
{
  "id": 1,
  "source": "ServerA",
  "destination": "ServerB",
  "latency": 12.5
}
```

**curl**
```bash
curl -X POST http://127.0.0.1:8000/edges \
  -H "Content-Type: application/json" \
  -d '{"source": "ServerA", "destination": "ServerB", "latency": 12.5}'
```

---

### 3. Get Shortest Route — `POST /routes/shortest`

**Request**
```json
{
  "source": "ServerA",
  "destination": "ServerD"
}
```

**Success Response (`200 OK`)**
```json
{
  "total_latency": 23.4,
  "path": ["ServerA", "ServerB", "ServerD"]
}
```

**No Route Response (`404 Not Found`)**
```json
{
  "error": "No path exists between ServerA and ServerD"
}
```

**curl**
```bash
curl -X POST http://127.0.0.1:8000/routes/shortest \
  -H "Content-Type: application/json" \
  -d '{"source": "ServerA", "destination": "ServerD"}'
```

---

### 4. Get Route Query History — `GET /routes/history`

Supports optional query parameters: `source`, `destination`, `limit`, `date_from`, `date_to`.

**Response (`200 OK`)**
```json
[
  {
    "id": 1,
    "source": "ServerA",
    "destination": "ServerD",
    "total_latency": 23.4,
    "path": ["ServerA", "ServerB", "ServerD"],
    "created_at": "2026-02-20T14:32:00Z"
  }
]
```

**curl**
```bash
curl "http://127.0.0.1:8000/routes/history?source=ServerA&limit=10"
```

---

### 5. Optional Node & Edge Management Endpoints

**List Nodes — `GET /nodes`**
```bash
curl http://127.0.0.1:8000/nodes
```

**List Edges — `GET /edges`**
```bash
curl http://127.0.0.1:8000/edges
```

**Delete Node — `DELETE /nodes/{id}`**
```bash
curl -X DELETE http://127.0.0.1:8000/nodes/1
```

**Delete Edge — `DELETE /edges/{id}`**
```bash
curl -X DELETE http://127.0.0.1:8000/edges/1
```
