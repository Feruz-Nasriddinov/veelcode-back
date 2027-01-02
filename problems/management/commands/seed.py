import os
import random
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from daily_tasks.models import Choice, Question
from problems.models import Comment, Like, PullRequest, Ticket, TicketFile, UpdateTicket
from users.models import SocialAccount, Submission, User, UserLocation

TIMEZONES = [
    'UTC', 'Asia/Tokyo', 'Asia/Tashkent', 'Europe/Berlin', 'Europe/London',
    'America/New_York', 'America/Los_Angeles', 'Australia/Sydney',
]

USERNAMES = [
    'alice', 'bob', 'carol', 'dave', 'erin', 'frank', 'grace', 'heidi', 'ivan', 'judy',
]

TIME_REQUIRED = {'easy': 30, 'medium': 60, 'hard': 120}


def django_project(apps, urls, rest_framework=False):
    installed = ['django.contrib.auth', 'django.contrib.contenttypes', *apps]
    if rest_framework:
        installed.append('rest_framework')
    settings_py = (
        'from pathlib import Path\n'
        '\n'
        'BASE_DIR = Path(__file__).resolve().parent.parent\n'
        'SECRET_KEY = "local-dev-only"\n'
        'DEBUG = True\n'
        'ALLOWED_HOSTS = ["localhost", "127.0.0.1"]\n'
        'ROOT_URLCONF = "config.urls"\n'
        'USE_TZ = True\n'
        'DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"\n'
        f'INSTALLED_APPS = {installed!r}\n'
        'MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]\n'
        'DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}\n'
    )
    if rest_framework:
        settings_py += (
            'REST_FRAMEWORK = {\n'
            '    "DEFAULT_AUTHENTICATION_CLASSES": [],\n'
            '    "DEFAULT_PERMISSION_CLASSES": [],\n'
            '    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],\n'
            '}\n'
        )
    requirements = 'Django>=6.1\n' + ('djangorestframework>=3.18\n' if rest_framework else '')
    return {
        'requirements.txt': requirements,
        'manage.py': (
            'import os\n'
            'import sys\n'
            '\n'
            'if __name__ == "__main__":\n'
            '    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n'
            '    from django.core.management import execute_from_command_line\n'
            '\n'
            '    execute_from_command_line(sys.argv)\n'
        ),
        'config/__init__.py': '',
        'config/settings.py': settings_py,
        'config/urls.py': urls,
    }


def vite_app(name, main_file, main_source):
    return {
        'package.json': (
            '{\n'
            f'  "name": "{name}",\n'
            '  "private": true,\n'
            '  "type": "module",\n'
            '  "scripts": {"dev": "vite", "build": "vite build"},\n'
            '  "dependencies": {"react": "19.3.0", "react-dom": "19.3.0"},\n'
            '  "devDependencies": {"vite": "8.3.0", "@vitejs/plugin-react": "6.1.1"}\n'
            '}\n'
        ),
        'index.html': (
            '<!doctype html>\n'
            '<html lang="en">\n'
            '  <body>\n'
            '    <div id="root"></div>\n'
            f'    <script type="module" src="/src/{main_file}"></script>\n'
            '  </body>\n'
            '</html>\n'
        ),
        'vite.config.js': (
            'import { defineConfig } from "vite";\n'
            'import react from "@vitejs/plugin-react";\n'
            '\n'
            'export default defineConfig({ plugins: [react()] });\n'
        ),
        f'src/{main_file}': main_source,
    }


LOGIN_FILES = {
    **django_project(
        ['accounts'],
        'from django.urls import path\n'
        '\n'
        'from accounts.views import LoginView\n'
        '\n'
        'urlpatterns = [path("login/", LoginView.as_view())]\n',
        rest_framework=True,
    ),
    'README.md': (
        '# Auth service\n'
        '\n'
        '`POST /login/` with `{"username": ..., "password": ...}`.\n'
        '\n'
        'A wrong password or an unknown user crashes the view with a 500. It should return 401.\n'
        'A request that is missing the username or the password should return 400.\n'
        '\n'
        'A demo user `alice` / `wonderland` is created by a migration.\n'
        '\n'
        '```\n'
        'pip install -r requirements.txt\n'
        'python manage.py migrate\n'
        'python manage.py runserver\n'
        '```\n'
    ),
    'accounts/__init__.py': '',
    'accounts/migrations/__init__.py': '',
    'accounts/migrations/0001_demo_user.py': (
        'from django.contrib.auth.hashers import make_password\n'
        'from django.db import migrations\n'
        '\n'
        '\n'
        'def create_demo_user(apps, schema_editor):\n'
        '    User = apps.get_model("auth", "User")\n'
        '    User.objects.create(username="alice", password=make_password("wonderland"))\n'
        '\n'
        '\n'
        'class Migration(migrations.Migration):\n'
        '    dependencies = [("auth", "0012_alter_user_first_name_max_length")]\n'
        '\n'
        '    operations = [migrations.RunPython(create_demo_user, migrations.RunPython.noop)]\n'
    ),
    'accounts/views.py': (
        'from django.contrib.auth import authenticate\n'
        'from rest_framework.response import Response\n'
        'from rest_framework.views import APIView\n'
        '\n'
        '\n'
        'class LoginView(APIView):\n'
        '    def post(self, request):\n'
        '        user = authenticate(username=request.data["username"], password=request.data["password"])\n'
        '        return Response({"id": user.id, "username": user.username})\n'
    ),
}

LOGIN_HIDDEN = {
    'tests/test_hidden_login.py': (
        'def test_correct_password_logs_in(client):\n'
        '    response = client.post("/login/", json={"username": "alice", "password": "wonderland"})\n'
        '    assert response.status_code == 200\n'
        '    assert response.json()["username"] == "alice"\n'
        '\n'
        '\n'
        'def test_wrong_password_returns_401(client):\n'
        '    response = client.post("/login/", json={"username": "alice", "password": "nope"})\n'
        '    assert response.status_code == 401\n'
        '\n'
        '\n'
        'def test_unknown_user_returns_401(client):\n'
        '    response = client.post("/login/", json={"username": "mallory", "password": "wonderland"})\n'
        '    assert response.status_code == 401\n'
        '\n'
        '\n'
        'def test_missing_password_returns_400(client):\n'
        '    response = client.post("/login/", json={"username": "alice"})\n'
        '    assert response.status_code == 400\n'
    ),
}

NOTES_FILES = {
    **django_project(
        ['notes'],
        'from django.urls import path\n'
        '\n'
        'from notes import views\n'
        '\n'
        'urlpatterns = [\n'
        '    path("notes/", views.note_list),\n'
        '    path("notes/<int:note_id>/", views.note_detail),\n'
        ']\n',
    ),
    'README.md': (
        '# Notes\n'
        '\n'
        'Support keeps restoring notes from backups because `DELETE /notes/<id>/` removes the row.\n'
        '\n'
        'Add soft delete:\n'
        '\n'
        '- `DELETE /notes/<id>/` sets a `deleted_at` timestamp instead of deleting the row, and still returns 204.\n'
        '- Deleted notes no longer show up in `GET /notes/`, and `GET /notes/<id>/` returns 404 for them.\n'
        '- New endpoint `GET /notes/trash/` lists deleted notes (`id`, `body`, `deleted_at`), and nothing else.\n'
        '\n'
        'Remember to include the migration for the new field.\n'
    ),
    'notes/__init__.py': '',
    'notes/models.py': (
        'from django.db import models\n'
        '\n'
        '\n'
        'class Note(models.Model):\n'
        '    body = models.TextField()\n'
        '    created_at = models.DateTimeField(auto_now_add=True)\n'
    ),
    'notes/migrations/__init__.py': '',
    'notes/migrations/0001_initial.py': (
        'from django.db import migrations, models\n'
        '\n'
        '\n'
        'class Migration(migrations.Migration):\n'
        '    initial = True\n'
        '\n'
        '    dependencies = []\n'
        '\n'
        '    operations = [\n'
        '        migrations.CreateModel(\n'
        '            name="Note",\n'
        '            fields=[\n'
        '                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),\n'
        '                ("body", models.TextField()),\n'
        '                ("created_at", models.DateTimeField(auto_now_add=True)),\n'
        '            ],\n'
        '        ),\n'
        '    ]\n'
    ),
    'notes/views.py': (
        'import json\n'
        '\n'
        'from django.http import HttpResponse, JsonResponse\n'
        'from django.shortcuts import get_object_or_404\n'
        'from django.views.decorators.csrf import csrf_exempt\n'
        'from django.views.decorators.http import require_http_methods\n'
        '\n'
        'from .models import Note\n'
        '\n'
        '\n'
        'def serialize(note):\n'
        '    return {"id": note.id, "body": note.body, "created_at": note.created_at.isoformat()}\n'
        '\n'
        '\n'
        '@csrf_exempt\n'
        '@require_http_methods(["GET", "POST"])\n'
        'def note_list(request):\n'
        '    if request.method == "POST":\n'
        '        body = json.loads(request.body or "{}").get("body", "")\n'
        '        if not body:\n'
        '            return JsonResponse({"detail": "body is required"}, status=400)\n'
        '        note = Note.objects.create(body=body)\n'
        '        return JsonResponse(serialize(note), status=201)\n'
        '    return JsonResponse([serialize(note) for note in Note.objects.order_by("id")], safe=False)\n'
        '\n'
        '\n'
        '@csrf_exempt\n'
        '@require_http_methods(["GET", "DELETE"])\n'
        'def note_detail(request, note_id):\n'
        '    note = get_object_or_404(Note, pk=note_id)\n'
        '    if request.method == "DELETE":\n'
        '        note.delete()\n'
        '        return HttpResponse(status=204)\n'
        '    return JsonResponse(serialize(note))\n'
    ),
}

NOTES_HIDDEN = {
    'tests/test_hidden_soft_delete.py': (
        'def create(client, body):\n'
        '    response = client.post("/notes/", json={"body": body})\n'
        '    assert response.status_code == 201\n'
        '    return response.json()["id"]\n'
        '\n'
        '\n'
        'def test_deleted_note_is_hidden_from_the_list(client):\n'
        '    keep, drop = create(client, "keep"), create(client, "drop")\n'
        '    assert client.delete(f"/notes/{drop}/").status_code == 204\n'
        '    ids = [note["id"] for note in client.get("/notes/").json()]\n'
        '    assert keep in ids and drop not in ids\n'
        '\n'
        '\n'
        'def test_deleted_note_detail_returns_404(client):\n'
        '    note_id = create(client, "gone")\n'
        '    client.delete(f"/notes/{note_id}/")\n'
        '    assert client.get(f"/notes/{note_id}/").status_code == 404\n'
        '\n'
        '\n'
        'def test_deleted_note_is_kept_in_the_trash(client):\n'
        '    note_id = create(client, "recoverable")\n'
        '    client.delete(f"/notes/{note_id}/")\n'
        '    trash = {note["id"]: note for note in client.get("/notes/trash/").json()}\n'
        '    assert trash[note_id]["body"] == "recoverable"\n'
        '    assert trash[note_id]["deleted_at"]\n'
        '\n'
        '\n'
        'def test_trash_does_not_list_live_notes(client):\n'
        '    note_id = create(client, "still here")\n'
        '    ids = [note["id"] for note in client.get("/notes/trash/").json()]\n'
        '    assert note_id not in ids\n'
    ),
}

INVENTORY_FILES = {
    **django_project(
        ['inventory'],
        'from django.urls import path\n'
        '\n'
        'from inventory import views\n'
        '\n'
        'urlpatterns = [\n'
        '    path("items/", views.ItemListView.as_view()),\n'
        '    path("items/<int:item_id>/", views.ItemDetailView.as_view()),\n'
        '    path("items/<int:item_id>/reserve/", views.ReserveView.as_view()),\n'
        ']\n',
        rest_framework=True,
    ),
    'README.md': (
        '# Inventory\n'
        '\n'
        'During a flash sale we sold 40 units of an item that had 5 in stock.\n'
        '\n'
        '- `POST /items/` with `{"name": ..., "stock": ...}` creates an item.\n'
        '- `POST /items/<id>/reserve/` with `{"qty": ...}` returns 200 when the stock was reserved, 409 when there is not enough.\n'
        '\n'
        'Concurrent reservations must never reserve more than the stock. A quantity below 1 must be rejected with 400.\n'
        '\n'
        '`notify_warehouse` stands in for a slow HTTP call to the warehouse service (about 100ms) and has to stay.\n'
        'The app runs on SQLite, so `select_for_update` will not help here.\n'
    ),
    'inventory/__init__.py': '',
    'inventory/models.py': (
        'from django.db import models\n'
        '\n'
        '\n'
        'class Item(models.Model):\n'
        '    name = models.CharField(max_length=100)\n'
        '    stock = models.PositiveIntegerField(default=0)\n'
    ),
    'inventory/migrations/__init__.py': '',
    'inventory/migrations/0001_initial.py': (
        'from django.db import migrations, models\n'
        '\n'
        '\n'
        'class Migration(migrations.Migration):\n'
        '    initial = True\n'
        '\n'
        '    dependencies = []\n'
        '\n'
        '    operations = [\n'
        '        migrations.CreateModel(\n'
        '            name="Item",\n'
        '            fields=[\n'
        '                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),\n'
        '                ("name", models.CharField(max_length=100)),\n'
        '                ("stock", models.PositiveIntegerField(default=0)),\n'
        '            ],\n'
        '        ),\n'
        '    ]\n'
    ),
    'inventory/warehouse.py': (
        'import time\n'
        '\n'
        '\n'
        'def notify_warehouse(item_id, qty):\n'
        '    time.sleep(0.1)\n'
    ),
    'inventory/services.py': (
        'from .models import Item\n'
        'from .warehouse import notify_warehouse\n'
        '\n'
        '\n'
        'def reserve(item_id, qty):\n'
        '    item = Item.objects.get(pk=item_id)\n'
        '    if item.stock < qty:\n'
        '        return False\n'
        '    notify_warehouse(item_id, qty)\n'
        '    item.stock -= qty\n'
        '    item.save()\n'
        '    return True\n'
    ),
    'inventory/views.py': (
        'from django.shortcuts import get_object_or_404\n'
        'from rest_framework import serializers, status\n'
        'from rest_framework.response import Response\n'
        'from rest_framework.views import APIView\n'
        '\n'
        'from .models import Item\n'
        'from .services import reserve\n'
        '\n'
        '\n'
        'class ItemSerializer(serializers.ModelSerializer):\n'
        '    class Meta:\n'
        '        model = Item\n'
        '        fields = ["id", "name", "stock"]\n'
        '\n'
        '\n'
        'class ReservationSerializer(serializers.Serializer):\n'
        '    qty = serializers.IntegerField()\n'
        '\n'
        '\n'
        'class ItemListView(APIView):\n'
        '    def post(self, request):\n'
        '        serializer = ItemSerializer(data=request.data)\n'
        '        serializer.is_valid(raise_exception=True)\n'
        '        serializer.save()\n'
        '        return Response(serializer.data, status=status.HTTP_201_CREATED)\n'
        '\n'
        '\n'
        'class ItemDetailView(APIView):\n'
        '    def get(self, request, item_id):\n'
        '        return Response(ItemSerializer(get_object_or_404(Item, pk=item_id)).data)\n'
        '\n'
        '\n'
        'class ReserveView(APIView):\n'
        '    def post(self, request, item_id):\n'
        '        get_object_or_404(Item, pk=item_id)\n'
        '        serializer = ReservationSerializer(data=request.data)\n'
        '        serializer.is_valid(raise_exception=True)\n'
        '        if not reserve(item_id, serializer.validated_data["qty"]):\n'
        '            return Response({"detail": "Not enough stock"}, status=status.HTTP_409_CONFLICT)\n'
        '        return Response({"reserved": True})\n'
    ),
}

INVENTORY_HELPERS = (
    'def create_item(client, stock):\n'
    '    response = client.post("/items/", json={"name": "Widget", "stock": stock})\n'
    '    assert response.status_code == 201\n'
    '    return response.json()["id"]\n'
    '\n'
    '\n'
    'def stock_of(client, item_id):\n'
    '    return client.get(f"/items/{item_id}/").json()["stock"]\n'
)

INVENTORY_HIDDEN = {
    'tests/test_hidden_reserve.py': (
        'from concurrent.futures import ThreadPoolExecutor\n'
        '\n'
        'import requests\n'
        '\n'
        '\n'
        + INVENTORY_HELPERS +
        '\n'
        '\n'
        'def test_reservation_reduces_stock(client):\n'
        '    item_id = create_item(client, 5)\n'
        '    assert client.post(f"/items/{item_id}/reserve/", json={"qty": 2}).status_code == 200\n'
        '    assert stock_of(client, item_id) == 3\n'
        '\n'
        '\n'
        'def test_reserving_more_than_the_stock_is_rejected(client):\n'
        '    item_id = create_item(client, 1)\n'
        '    assert client.post(f"/items/{item_id}/reserve/", json={"qty": 2}).status_code == 409\n'
        '    assert stock_of(client, item_id) == 1\n'
        '\n'
        '\n'
        'def test_concurrent_reservations_never_oversell(client, app_url):\n'
        '    item_id = create_item(client, 5)\n'
        '\n'
        '    def reserve_one(_):\n'
        '        return requests.post(\n'
        '            f"{app_url}/items/{item_id}/reserve/", json={"qty": 1},\n'
        '            headers={"Host": "localhost"}, timeout=30,\n'
        '        ).status_code\n'
        '\n'
        '    with ThreadPoolExecutor(max_workers=10) as pool:\n'
        '        codes = list(pool.map(reserve_one, range(10)))\n'
        '\n'
        '    assert codes.count(200) == 5\n'
        '    assert codes.count(409) == 5\n'
        '    assert stock_of(client, item_id) == 0\n'
    ),
    'tests/test_hidden_reserve_edge.py': (
        INVENTORY_HELPERS +
        '\n'
        '\n'
        'def test_zero_quantity_is_rejected(client):\n'
        '    item_id = create_item(client, 3)\n'
        '    assert client.post(f"/items/{item_id}/reserve/", json={"qty": 0}).status_code == 400\n'
        '\n'
        '\n'
        'def test_negative_quantity_is_rejected_and_stock_is_unchanged(client):\n'
        '    item_id = create_item(client, 3)\n'
        '    assert client.post(f"/items/{item_id}/reserve/", json={"qty": -3}).status_code == 400\n'
        '    assert stock_of(client, item_id) == 3\n'
    ),
}

TODO_FILES = {
    **vite_app(
        'todo-app', 'main.jsx',
        'import { createRoot } from "react-dom/client";\n'
        'import App from "./App.jsx";\n'
        '\n'
        'createRoot(document.getElementById("root")).render(<App />);\n',
    ),
    'README.md': (
        '# Todo app\n'
        '\n'
        'With a few hundred todos the search box lags, because every keystroke re-renders every item.\n'
        '\n'
        'Typing in the search box must not re-render items that stay visible, and toggling one todo must\n'
        're-render only that todo. Filtering and toggling must keep working.\n'
        '\n'
        '`TodoItem` calls `logRender` on each render; QA reads `window.renderLog` to count renders. Keep that call.\n'
        '\n'
        '```\n'
        'npm install\n'
        'npm run dev\n'
        '```\n'
    ),
    'src/renderLog.js': (
        'export function logRender(id) {\n'
        '  window.renderLog = window.renderLog || [];\n'
        '  window.renderLog.push(id);\n'
        '}\n'
    ),
    'src/App.jsx': (
        'import { useState } from "react";\n'
        'import TodoList from "./TodoList.jsx";\n'
        '\n'
        'const INITIAL_TODOS = [\n'
        '  { id: 1, title: "Buy milk", done: false },\n'
        '  { id: 2, title: "Walk the dog", done: false },\n'
        '  { id: 3, title: "Write the weekly report", done: false },\n'
        '  { id: 4, title: "Water the plants", done: true },\n'
        '];\n'
        '\n'
        'export default function App() {\n'
        '  const [todos, setTodos] = useState(INITIAL_TODOS);\n'
        '  const [query, setQuery] = useState("");\n'
        '\n'
        '  function toggle(id) {\n'
        '    setTodos((current) => current.map((t) => (t.id === id ? { ...t, done: !t.done } : t)));\n'
        '  }\n'
        '\n'
        '  return (\n'
        '    <main>\n'
        '      <input aria-label="Search" value={query} onChange={(e) => setQuery(e.target.value)} />\n'
        '      <TodoList todos={todos} query={query} onToggle={toggle} />\n'
        '    </main>\n'
        '  );\n'
        '}\n'
    ),
    'src/TodoList.jsx': (
        'import TodoItem from "./TodoItem.jsx";\n'
        '\n'
        'export default function TodoList({ todos, query, onToggle }) {\n'
        '  const visible = todos.filter((t) => t.title.toLowerCase().includes(query.toLowerCase()));\n'
        '  return (\n'
        '    <ul>\n'
        '      {visible.map((t) => (\n'
        '        <TodoItem key={t.id} todo={t} onToggle={() => onToggle(t.id)} />\n'
        '      ))}\n'
        '    </ul>\n'
        '  );\n'
        '}\n'
    ),
    'src/TodoItem.jsx': (
        'import { logRender } from "./renderLog.js";\n'
        '\n'
        'export default function TodoItem({ todo, onToggle }) {\n'
        '  logRender(todo.id);\n'
        '  return (\n'
        '    <li>\n'
        '      <label>\n'
        '        <input type="checkbox" checked={todo.done} onChange={onToggle} />\n'
        '        {todo.title}\n'
        '      </label>\n'
        '    </li>\n'
        '  );\n'
        '}\n'
    ),
}

TODO_HIDDEN = {
    'tests/test_hidden_todo_list.py': (
        'from playwright.sync_api import expect\n'
        '\n'
        '\n'
        'def open_app(page):\n'
        '    page.goto("/")\n'
        '    expect(page.get_by_role("listitem")).to_have_count(4)\n'
        '    return len(page.evaluate("window.renderLog"))\n'
        '\n'
        '\n'
        'def test_every_item_renders_on_load(page):\n'
        '    open_app(page)\n'
        '    assert sorted(page.evaluate("window.renderLog")) == [1, 2, 3, 4]\n'
        '\n'
        '\n'
        'def test_search_filters_the_list(page):\n'
        '    open_app(page)\n'
        '    page.get_by_label("Search").fill("milk")\n'
        '    expect(page.get_by_role("listitem")).to_have_text(["Buy milk"])\n'
        '\n'
        '\n'
        'def test_typing_does_not_rerender_visible_items(page):\n'
        '    before = open_app(page)\n'
        '    page.get_by_label("Search").press_sequentially("w")\n'
        '    expect(page.get_by_role("listitem")).to_have_count(3)\n'
        '    assert page.evaluate("window.renderLog")[before:] == []\n'
        '\n'
        '\n'
        'def test_toggling_rerenders_only_that_item(page):\n'
        '    before = open_app(page)\n'
        '    page.get_by_label("Buy milk").check()\n'
        '    expect(page.get_by_label("Buy milk")).to_be_checked()\n'
        '    assert page.evaluate("window.renderLog")[before:] == [1]\n'
    ),
}

PROFILE_FILES = {
    **vite_app(
        'profile-form', 'main.tsx',
        'import { createRoot } from "react-dom/client";\n'
        'import { ProfileForm } from "./ProfileForm";\n'
        '\n'
        'createRoot(document.getElementById("root")!).render(<ProfileForm />);\n',
    ),
    'README.md': (
        '# Profile form\n'
        '\n'
        'Users double click Save and we create two profiles.\n'
        '\n'
        'While a save is in flight the Save button must be disabled, so a double click sends one request.\n'
        'Once the save finishes the button must work again.\n'
        '\n'
        '`src/api.ts` is a stub of the real API client: it waits 500ms and records each call in `window.saveCalls`.\n'
    ),
    'src/api.ts': (
        'export interface Profile {\n'
        '  name: string;\n'
        '}\n'
        '\n'
        'declare global {\n'
        '  interface Window {\n'
        '    saveCalls: Profile[];\n'
        '  }\n'
        '}\n'
        '\n'
        'window.saveCalls = [];\n'
        '\n'
        'export async function saveProfile(profile: Profile): Promise<void> {\n'
        '  window.saveCalls.push(profile);\n'
        '  await new Promise((resolve) => setTimeout(resolve, 500));\n'
        '}\n'
    ),
    'src/ProfileForm.tsx': (
        'import { useState, type FormEvent } from "react";\n'
        'import { saveProfile } from "./api";\n'
        '\n'
        'export function ProfileForm() {\n'
        '  const [name, setName] = useState("");\n'
        '  const [status, setStatus] = useState("");\n'
        '\n'
        '  async function handleSubmit(event: FormEvent) {\n'
        '    event.preventDefault();\n'
        '    await saveProfile({ name });\n'
        '    setStatus("Saved");\n'
        '  }\n'
        '\n'
        '  return (\n'
        '    <form onSubmit={handleSubmit}>\n'
        '      <label>\n'
        '        Name\n'
        '        <input value={name} onChange={(e) => setName(e.target.value)} />\n'
        '      </label>\n'
        '      <button type="submit">Save</button>\n'
        '      <p role="status">{status}</p>\n'
        '    </form>\n'
        '  );\n'
        '}\n'
    ),
}

PROFILE_HIDDEN = {
    'tests/test_hidden_profile_form.py': (
        'from playwright.sync_api import expect\n'
        '\n'
        '\n'
        'def fill_name(page):\n'
        '    page.goto("/")\n'
        '    page.get_by_label("Name").fill("Ada")\n'
        '\n'
        '\n'
        'def test_double_click_saves_once(page):\n'
        '    fill_name(page)\n'
        '    page.get_by_role("button").dblclick()\n'
        '    expect(page.get_by_role("status")).to_have_text("Saved")\n'
        '    assert page.evaluate("window.saveCalls.length") == 1\n'
        '\n'
        '\n'
        'def test_button_is_disabled_while_saving(page):\n'
        '    fill_name(page)\n'
        '    page.get_by_role("button").click()\n'
        '    expect(page.get_by_role("button")).to_be_disabled()\n'
        '\n'
        '\n'
        'def test_button_works_again_after_saving(page):\n'
        '    fill_name(page)\n'
        '    page.get_by_role("button").click()\n'
        '    expect(page.get_by_role("status")).to_have_text("Saved")\n'
        '    expect(page.get_by_role("button")).to_be_enabled()\n'
        '    page.get_by_role("button").click()\n'
        '    page.wait_for_function("window.saveCalls.length === 2")\n'
    ),
}

PRODUCT_PAGE_FILES = {
    'package.json': (
        '{\n'
        '  "name": "shop",\n'
        '  "private": true,\n'
        '  "scripts": {"dev": "next dev", "build": "next build", "start": "next start"},\n'
        '  "dependencies": {"next": "16.3.6", "react": "19.3.0", "react-dom": "19.3.0"},\n'
        '  "devDependencies": {"typescript": "5.9.3", "@types/node": "26.6.2", "@types/react": "19.3.0", "@types/react-dom": "19.3.0"}\n'
        '}\n'
    ),
    'tsconfig.json': (
        '{\n'
        '  "compilerOptions": {\n'
        '    "target": "ES2022",\n'
        '    "lib": ["dom", "dom.iterable", "esnext"],\n'
        '    "allowJs": false,\n'
        '    "skipLibCheck": true,\n'
        '    "strict": true,\n'
        '    "noEmit": true,\n'
        '    "esModuleInterop": true,\n'
        '    "module": "esnext",\n'
        '    "moduleResolution": "bundler",\n'
        '    "resolveJsonModule": true,\n'
        '    "isolatedModules": true,\n'
        '    "jsx": "react-jsx",\n'
        '    "incremental": true,\n'
        '    "plugins": [{"name": "next"}]\n'
        '  },\n'
        '  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx"],\n'
        '  "exclude": ["node_modules"]\n'
        '}\n'
    ),
    'README.md': (
        '# Shop\n'
        '\n'
        'Product pages are rendered on every request, and the catalogue service cannot keep up.\n'
        '\n'
        'Make `/products/<id>` static: prerender the known products at build time and revalidate them\n'
        'every 60 seconds. Unknown products must still return 404.\n'
        '\n'
        '```\n'
        'npm install\n'
        'npm run build && npm start\n'
        '```\n'
    ),
    'app/layout.tsx': (
        'export default function RootLayout({ children }: { children: React.ReactNode }) {\n'
        '  return (\n'
        '    <html lang="en">\n'
        '      <body>{children}</body>\n'
        '    </html>\n'
        '  );\n'
        '}\n'
    ),
    'lib/products.ts': (
        'export interface Product {\n'
        '  id: string;\n'
        '  name: string;\n'
        '  price: number;\n'
        '}\n'
        '\n'
        'const PRODUCTS: Product[] = [\n'
        '  { id: "1", name: "Mechanical keyboard", price: 129 },\n'
        '  { id: "2", name: "Standing desk", price: 499 },\n'
        '  { id: "3", name: "Noise-cancelling headphones", price: 249 },\n'
        '];\n'
        '\n'
        'export async function getProduct(id: string): Promise<Product | undefined> {\n'
        '  return PRODUCTS.find((product) => product.id === id);\n'
        '}\n'
        '\n'
        'export async function getProductIds(): Promise<string[]> {\n'
        '  return PRODUCTS.map((product) => product.id);\n'
        '}\n'
    ),
    'app/products/[id]/page.tsx': (
        'import { notFound } from "next/navigation";\n'
        'import { getProduct } from "../../../lib/products";\n'
        '\n'
        'export const dynamic = "force-dynamic";\n'
        '\n'
        'export default async function ProductPage({ params }: { params: Promise<{ id: string }> }) {\n'
        '  const { id } = await params;\n'
        '  const product = await getProduct(id);\n'
        '  if (!product) notFound();\n'
        '\n'
        '  return (\n'
        '    <main>\n'
        '      <h1>{product.name}</h1>\n'
        '      <p>${product.price}</p>\n'
        '    </main>\n'
        '  );\n'
        '}\n'
    ),
}

PRODUCT_PAGE_HIDDEN = {
    'tests/test_hidden_product_page.py': (
        'from playwright.sync_api import expect\n'
        '\n'
        '\n'
        'def test_product_page_renders(page):\n'
        '    page.goto("/products/1")\n'
        '    expect(page.get_by_role("heading")).to_have_text("Mechanical keyboard")\n'
        '\n'
        '\n'
        'def test_unknown_product_returns_404(page):\n'
        '    assert page.request.get("/products/999").status == 404\n'
        '\n'
        '\n'
        'def test_known_product_is_prerendered(page):\n'
        '    response = page.request.get("/products/2")\n'
        '    assert response.ok\n'
        '    assert response.headers.get("x-nextjs-prerender") == "1"\n'
        '\n'
        '\n'
        'def test_product_page_revalidates_every_60_seconds(page):\n'
        '    response = page.request.get("/products/3")\n'
        '    assert response.ok\n'
        '    assert "s-maxage=60," in response.headers.get("cache-control", "") + ","\n'
    ),
}

DOCKERFILE_HIDDEN = {
    'tests/test_hidden_dockerfile.py': (
        'def stages(submission_dir):\n'
        '    result = []\n'
        '    for raw in (submission_dir / "Dockerfile").read_text().splitlines():\n'
        '        line = raw.strip()\n'
        '        if not line or line.startswith("#"):\n'
        '            continue\n'
        '        if line.upper().startswith("FROM "):\n'
        '            result.append([line])\n'
        '        elif result:\n'
        '            result[-1].append(line)\n'
        '    return result\n'
        '\n'
        '\n'
        'def instructions(stage, name):\n'
        '    return [line.split(None, 1)[1] for line in stage if line.split(None, 1)[0].upper() == name and " " in line]\n'
        '\n'
        '\n'
        'def test_uses_a_multi_stage_build(submission_dir):\n'
        '    assert len(stages(submission_dir)) >= 2\n'
        '\n'
        '\n'
        'def test_final_stage_runs_as_a_non_root_user(submission_dir):\n'
        '    users = instructions(stages(submission_dir)[-1], "USER")\n'
        '    assert users and users[-1].split(":")[0] not in ("root", "0")\n'
        '\n'
        '\n'
        'def test_final_stage_uses_a_small_base_image(submission_dir):\n'
        '    words = [w for w in stages(submission_dir)[-1][0].split()[1:] if not w.startswith("--")]\n'
        '    assert any(tag in words[0] for tag in ("slim", "alpine", "distroless"))\n'
        '\n'
        '\n'
        'def test_app_still_starts_with_gunicorn(submission_dir):\n'
        '    final = stages(submission_dir)[-1]\n'
        '    commands = instructions(final, "CMD") + instructions(final, "ENTRYPOINT")\n'
        '    assert any("gunicorn" in command for command in commands)\n'
    ),
}

CI_HIDDEN = {
    'tests/test_hidden_ci.py': (
        'import yaml\n'
        '\n'
        '\n'
        'def steps(submission_dir):\n'
        '    workflow = yaml.safe_load((submission_dir / ".github/workflows/ci.yml").read_text())\n'
        '    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]\n'
        '\n'
        '\n'
        'def commands(submission_dir):\n'
        '    return "\\n".join(str(step.get("run", "")) for step in steps(submission_dir))\n'
        '\n'
        '\n'
        'def caches_npm(step):\n'
        '    uses = str(step.get("uses", ""))\n'
        '    options = step.get("with") or {}\n'
        '    if uses.startswith("actions/setup-node@"):\n'
        '        return options.get("cache") == "npm"\n'
        '    if uses.startswith("actions/cache@"):\n'
        '        return "package-lock.json" in str(options.get("key", ""))\n'
        '    return False\n'
        '\n'
        '\n'
        'def test_dependencies_are_cached_on_the_lock_file(submission_dir):\n'
        '    assert any(caches_npm(step) for step in steps(submission_dir))\n'
        '\n'
        '\n'
        'def test_installs_exactly_what_the_lock_file_says(submission_dir):\n'
        '    run = commands(submission_dir)\n'
        '    assert "npm ci" in run and "npm install" not in run\n'
        '\n'
        '\n'
        'def test_tests_still_run(submission_dir):\n'
        '    run = commands(submission_dir)\n'
        '    assert "npm test" in run or "npm run test" in run\n'
    ),
}

COMPOSE_HIDDEN = {
    'tests/test_hidden_compose.py': (
        'import yaml\n'
        '\n'
        '\n'
        'def services(submission_dir):\n'
        '    return yaml.safe_load((submission_dir / "docker-compose.yml").read_text())["services"]\n'
        '\n'
        '\n'
        'def test_db_has_a_pg_isready_healthcheck(submission_dir):\n'
        '    check = (services(submission_dir)["db"].get("healthcheck") or {}).get("test", "")\n'
        '    assert "pg_isready" in (" ".join(check) if isinstance(check, list) else str(check))\n'
        '\n'
        '\n'
        'def test_app_waits_for_a_healthy_db(submission_dir):\n'
        '    depends_on = services(submission_dir)["app"].get("depends_on")\n'
        '    assert isinstance(depends_on, dict)\n'
        '    assert (depends_on.get("db") or {}).get("condition") == "service_healthy"\n'
        '\n'
        '\n'
        'def test_app_is_still_published_on_port_8000(submission_dir):\n'
        '    ports = [str(port) for port in services(submission_dir)["app"].get("ports", [])]\n'
        '    assert "8000:8000" in ports\n'
    ),
}

TICKETS = [
    {
        'title': 'Login endpoint returns 500 on wrong password',
        'description': 'The login view crashes instead of returning 401 when the password is wrong. Fix it so bad credentials get a clean 401 and incomplete requests get a 400.',
        'difficulty': 'easy', 'field': 'backend', 'language': 'python', 'framework': 'django rest framework',
        'files': LOGIN_FILES,
        'hidden': LOGIN_HIDDEN,
    },
    {
        'title': 'Add soft delete to the notes model',
        'description': 'Deleting a note should hide it instead of removing the row. Deleted notes must not show up in the list endpoint, and a new trash endpoint lists them.',
        'difficulty': 'medium', 'field': 'backend', 'language': 'python', 'framework': 'django',
        'files': NOTES_FILES,
        'hidden': NOTES_HIDDEN,
    },
    {
        'title': 'Race condition in inventory reservation',
        'description': 'Two concurrent orders can reserve the same last item. Make reservation safe under concurrency without locking the whole table, and reject quantities below 1.',
        'difficulty': 'hard', 'field': 'backend', 'language': 'python', 'framework': 'django rest framework',
        'files': INVENTORY_FILES,
        'hidden': INVENTORY_HIDDEN,
    },
    {
        'title': 'Todo list re-renders on every keystroke',
        'description': 'Typing in the search box re-renders every todo item. Stop the extra renders without changing what the list shows.',
        'difficulty': 'medium', 'field': 'frontend', 'language': 'javascript', 'framework': 'react',
        'time_required': 120,
        'files': TODO_FILES,
        'hidden': TODO_HIDDEN,
    },
    {
        'title': 'Form submits twice on double click',
        'description': 'Users can double click Save and create two records. Disable the button while the request is in flight.',
        'difficulty': 'easy', 'field': 'frontend', 'language': 'typescript', 'framework': 'react',
        'time_required': 120,
        'files': PROFILE_FILES,
        'hidden': PROFILE_HIDDEN,
    },
    {
        'title': 'Product page is not statically generated',
        'description': 'The product page is rendered on every request. Prerender the known products at build time and revalidate them every 60 seconds.',
        'difficulty': 'hard', 'field': 'frontend', 'language': 'typescript', 'framework': 'next.js',
        'time_required': 240,
        'files': PRODUCT_PAGE_FILES,
        'hidden': PRODUCT_PAGE_HIDDEN,
    },
    {
        'title': 'Dockerfile runs the app as root',
        'description': 'The production image runs as root and ships build tools. Use a non-root user and a multi-stage build with a small final image.',
        'difficulty': 'easy', 'field': 'devops', 'language': 'python', 'framework': 'django',
        'files': {
            'README.md': (
                '# API image\n'
                '\n'
                'Security flagged our image: it runs as root and ships compilers.\n'
                '\n'
                'Use a multi-stage build. The final stage must use a small base image (slim, alpine or distroless),\n'
                'run as a non-root user, and still start the app with gunicorn.\n'
            ),
            'requirements.txt': 'Django>=6.1\ngunicorn>=23.0\npsycopg[binary]>=3.2\n',
            'Dockerfile': (
                'FROM python:3.12\n'
                'WORKDIR /app\n'
                'COPY . .\n'
                'RUN pip install -r requirements.txt\n'
                'CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000"]\n'
            ),
        },
        'hidden': DOCKERFILE_HIDDEN,
    },
    {
        'title': 'CI pipeline never caches dependencies',
        'description': 'Every CI run reinstalls all packages and takes 6 minutes. Add dependency caching keyed on the lock file.',
        'difficulty': 'medium', 'field': 'devops', 'language': 'javascript', 'framework': 'next.js',
        'files': {
            'README.md': (
                '# CI\n'
                '\n'
                'Every run reinstalls all packages from scratch.\n'
                '\n'
                'Cache npm dependencies keyed on `package-lock.json`, install exactly what the lock file says,\n'
                'and keep running the tests.\n'
            ),
            'package.json': (
                '{\n'
                '  "name": "shop",\n'
                '  "private": true,\n'
                '  "scripts": {"build": "next build", "test": "node --test"}\n'
                '}\n'
            ),
            '.github/workflows/ci.yml': (
                'name: CI\n'
                'on: [push]\n'
                'jobs:\n'
                '  test:\n'
                '    runs-on: ubuntu-latest\n'
                '    steps:\n'
                '      - uses: actions/checkout@v4\n'
                '      - uses: actions/setup-node@v4\n'
                '        with:\n'
                '          node-version: 24\n'
                '      - run: npm install\n'
                '      - run: npm test\n'
            ),
        },
        'hidden': CI_HIDDEN,
    },
    {
        'title': 'Compose stack starts the app before the database',
        'description': 'The app container crashes on boot because Postgres is not ready yet. Add a healthcheck and wait on it.',
        'difficulty': 'medium', 'field': 'devops', 'language': 'python', 'framework': 'django',
        'files': {
            'README.md': (
                '# Stack\n'
                '\n'
                'On a cold start the app crashes because Postgres is not accepting connections yet.\n'
                '\n'
                'Give `db` a healthcheck based on `pg_isready` and make `app` wait until `db` is healthy.\n'
                'The app must stay published on port 8000.\n'
            ),
            'Dockerfile': (
                'FROM python:3.12-slim\n'
                'WORKDIR /app\n'
                'COPY . .\n'
                'RUN pip install -r requirements.txt\n'
                'CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000"]\n'
            ),
            'docker-compose.yml': (
                'services:\n'
                '  db:\n'
                '    image: postgres:16\n'
                '    environment:\n'
                '      POSTGRES_DB: app\n'
                '      POSTGRES_USER: app\n'
                '      POSTGRES_PASSWORD: app\n'
                '  app:\n'
                '    build: .\n'
                '    depends_on:\n'
                '      - db\n'
                '    environment:\n'
                '      DATABASE_URL: postgres://app:app@db:5432/app\n'
                '    ports:\n'
                '      - "8000:8000"\n'
            ),
        },
        'hidden': COMPOSE_HIDDEN,
    },
]

CODE_REVIEW_TICKETS = [
    {
        'title': 'Cache invalidation misses updated profiles',
        'description': 'Two pull requests change the profile cache in the accounts service. Decide which one is safe to merge.',
        'difficulty': 'easy', 'field': 'backend', 'language': 'python', 'framework': 'django',
        'source': 'https://github.com/acme/profile-service',
        'files': {
            'README.md': (
                '# Profile service\n'
                '\n'
                'Review the pull requests against `profiles/`.\n'
                'Profiles are cached for five minutes and must not serve stale data after a save.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Add per-user profile cache',
                'description': 'Caches serialized profiles for five minutes.',
                'is_mergeable': False,
                'files': {
                    'profiles/cache.py': {
                        'content': (
                            'from django.core.cache import cache\n'
                            '\n'
                            '\n'
                            'def get_cached_profile(user_id, loader):\n'
                            '    key = f"profile:{user_id}"\n'
                            '    profile = cache.get(key)\n'
                            '    if profile is None:\n'
                            '        profile = loader(user_id)\n'
                            '        cache.set(key, profile, timeout=300)\n'
                            '    return profile\n'
                            '\n'
                            '\n'
                            'def invalidate_profile(user_id):\n'
                            '    cache.delete(f"profile:{user_id}")\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                    'profiles/views.py': {
                        'content': (
                            'from django.http import JsonResponse\n'
                            '\n'
                            'from .cache import get_cached_profile\n'
                            'from .models import Profile\n'
                            '\n'
                            '\n'
                            'def profile_detail(request, user_id):\n'
                            '    data = get_cached_profile(\n'
                            '        user_id, lambda pk: Profile.objects.get(user_id=pk).data\n'
                            '    )\n'
                            '    return JsonResponse(data)\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Invalidate cache when a profile is saved',
                'description': 'Connects a post_save receiver that clears the cached profile.',
                'is_mergeable': True,
                'files': {
                    'profiles/signals.py': {
                        'content': (
                            'from django.db.models.signals import post_save\n'
                            'from django.dispatch import receiver\n'
                            '\n'
                            'from .cache import invalidate_profile\n'
                            'from .models import Profile\n'
                            '\n'
                            '\n'
                            '@receiver(post_save, sender=Profile)\n'
                            'def clear_profile_cache(sender, instance, **kwargs):\n'
                            '    invalidate_profile(instance.user_id)\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                    'profiles/apps.py': {
                        'content': (
                            'from django.apps import AppConfig\n'
                            '\n'
                            '\n'
                            'class ProfilesConfig(AppConfig):\n'
                            '    name = "profiles"\n'
                            '\n'
                            '    def ready(self):\n'
                            '        from . import signals\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
        ],
    },
    {
        'title': 'Review changes to the orders API',
        'description': 'Three pull requests touch the orders service. Merge only the changes that are safe for production.',
        'difficulty': 'medium', 'field': 'backend', 'language': 'python', 'framework': 'django rest framework',
        'source': 'https://github.com/acme/orders-api',
        'files': {
            'README.md': (
                '# Orders API\n'
                '\n'
                'Review the three pull requests for the orders service.\n'
                'Order records contain internal cost data that must not be exposed to customers.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Add bounded page size parameter',
                'description': 'Lets clients choose a page size up to 100 rows.',
                'is_mergeable': True,
                'files': {
                    'orders/pagination.py': {
                        'content': (
                            'from rest_framework.pagination import PageNumberPagination\n'
                            '\n'
                            '\n'
                            'class OrderPagination(PageNumberPagination):\n'
                            '    page_size = 20\n'
                            '    page_size_query_param = "page_size"\n'
                            '    max_page_size = 100\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                    'orders/views.py': {
                        'content': (
                            'from rest_framework.viewsets import ReadOnlyModelViewSet\n'
                            '\n'
                            'from .models import Order\n'
                            'from .pagination import OrderPagination\n'
                            'from .serializers import OrderSerializer\n'
                            '\n'
                            '\n'
                            'class OrderViewSet(ReadOnlyModelViewSet):\n'
                            '    serializer_class = OrderSerializer\n'
                            '    pagination_class = OrderPagination\n'
                            '\n'
                            '    def get_queryset(self):\n'
                            '        status = self.request.query_params.get("status")\n'
                            '        queryset = Order.objects.order_by("-created_at", "-id")\n'
                            '        return queryset.filter(status=status) if status else queryset\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Include internal cost in order serializer',
                'description': 'Adds cost_price to the order payload for client-side totals.',
                'is_mergeable': False,
                'files': {
                    'orders/serializers.py': {
                        'content': (
                            'from rest_framework import serializers\n'
                            '\n'
                            'from .models import Order\n'
                            '\n'
                            '\n'
                            'class OrderSerializer(serializers.ModelSerializer):\n'
                            '    class Meta:\n'
                            '        model = Order\n'
                            '        fields = ["id", "status", "total", "cost_price", "created_at"]\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Index orders by status and creation time',
                'description': 'Adds a composite index for the filtered orders list query.',
                'is_mergeable': True,
                'files': {
                    'orders/models.py': {
                        'content': (
                            'from django.db import models\n'
                            '\n'
                            '\n'
                            'class Order(models.Model):\n'
                            '    status = models.CharField(max_length=20)\n'
                            '    total = models.DecimalField(max_digits=10, decimal_places=2)\n'
                            '    cost_price = models.DecimalField(max_digits=10, decimal_places=2)\n'
                            '    created_at = models.DateTimeField(auto_now_add=True)\n'
                            '\n'
                            '    class Meta:\n'
                            '        indexes = [\n'
                            '            models.Index(fields=["status", "-created_at"], name="order_status_created_idx"),\n'
                            '        ]\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
        ],
    },
    {
        'title': 'Review customer API pull requests',
        'description': 'Two pull requests change the Spring customer service. Decide which ones are safe to merge.',
        'difficulty': 'hard', 'field': 'backend', 'language': 'java', 'framework': 'spring boot',
        'source': 'Private customer service repository',
        'files': {
            'README.md': (
                '# Customer service\n'
                '\n'
                'Review the pull requests for the customer REST API.\n'
                'Customer entities contain a password hash that must never reach API responses.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Return response DTOs from the customer controller',
                'description': 'Maps customers to a response record with only public fields.',
                'is_mergeable': True,
                'files': {
                    'src/main/java/com/acme/customers/CustomerResponse.java': {
                        'content': (
                            'package com.acme.customers;\n'
                            '\n'
                            'public record CustomerResponse(Long id, String email, String displayName) {\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                    'src/main/java/com/acme/customers/CustomerController.java': {
                        'content': (
                            'package com.acme.customers;\n'
                            '\n'
                            'import java.util.List;\n'
                            'import org.springframework.web.bind.annotation.GetMapping;\n'
                            'import org.springframework.web.bind.annotation.RequestMapping;\n'
                            'import org.springframework.web.bind.annotation.RestController;\n'
                            '\n'
                            '@RestController\n'
                            '@RequestMapping("/customers")\n'
                            'public class CustomerController {\n'
                            '    private final CustomerRepository repository;\n'
                            '\n'
                            '    public CustomerController(CustomerRepository repository) {\n'
                            '        this.repository = repository;\n'
                            '    }\n'
                            '\n'
                            '    @GetMapping\n'
                            '    public List<CustomerResponse> list() {\n'
                            '        return repository.findAll().stream()\n'
                            '            .map(customer -> new CustomerResponse(\n'
                            '                customer.getId(), customer.getEmail(), customer.getDisplayName()\n'
                            '            ))\n'
                            '            .toList();\n'
                            '    }\n'
                            '}\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Add admin endpoint returning customer entities',
                'description': 'Serializes the JPA entity directly so the admin UI can show every field.',
                'is_mergeable': False,
                'files': {
                    'src/main/java/com/acme/customers/AdminCustomerController.java': {
                        'content': (
                            'package com.acme.customers;\n'
                            '\n'
                            'import java.util.List;\n'
                            'import org.springframework.web.bind.annotation.GetMapping;\n'
                            'import org.springframework.web.bind.annotation.RequestMapping;\n'
                            'import org.springframework.web.bind.annotation.RestController;\n'
                            '\n'
                            '@RestController\n'
                            '@RequestMapping("/admin/customers")\n'
                            'public class AdminCustomerController {\n'
                            '    private final CustomerRepository repository;\n'
                            '\n'
                            '    public AdminCustomerController(CustomerRepository repository) {\n'
                            '        this.repository = repository;\n'
                            '    }\n'
                            '\n'
                            '    @GetMapping\n'
                            '    public List<Customer> list() {\n'
                            '        return repository.findAll();\n'
                            '    }\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
        ],
    },
    {
        'title': 'Product search shows stale results',
        'description': 'Two pull requests change the storefront search. Choose the changes that are safe to merge.',
        'difficulty': 'medium', 'field': 'frontend', 'language': 'javascript', 'framework': 'react',
        'source': 'https://github.com/acme/storefront',
        'files': {
            'README.md': (
                '# Storefront search\n'
                '\n'
                'Review the pull requests for the product search components.\n'
                'A slow response for an old query must never replace results for the current query.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Ignore stale search responses in ProductSearch',
                'description': 'Cleans up the previous request with an active flag when the query changes.',
                'is_mergeable': True,
                'files': {
                    'src/ProductSearch.jsx': {
                        'content': (
                            'import { useEffect, useState } from "react";\n'
                            'import { fetchProducts } from "./api.js";\n'
                            '\n'
                            'export function ProductSearch() {\n'
                            '  const [query, setQuery] = useState("");\n'
                            '  const [products, setProducts] = useState([]);\n'
                            '\n'
                            '  useEffect(() => {\n'
                            '    let active = true;\n'
                            '    fetchProducts(query).then((items) => {\n'
                            '      if (active) setProducts(items);\n'
                            '    });\n'
                            '    return () => {\n'
                            '      active = false;\n'
                            '    };\n'
                            '  }, [query]);\n'
                            '\n'
                            '  return (\n'
                            '    <main>\n'
                            '      <input aria-label="Search" value={query} onChange={(e) => setQuery(e.target.value)} />\n'
                            '      <ul>\n'
                            '        {products.map((product) => (\n'
                            '          <li key={product.id}>{product.name}</li>\n'
                            '        ))}\n'
                            '      </ul>\n'
                            '    </main>\n'
                            '  );\n'
                            '}\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Add instant search that accepts every response',
                'description': 'Updates the result list whenever any request finishes.',
                'is_mergeable': False,
                'files': {
                    'src/InstantSearch.jsx': {
                        'content': (
                            'import { useEffect, useState } from "react";\n'
                            'import { fetchProducts } from "./api.js";\n'
                            '\n'
                            'export function InstantSearch() {\n'
                            '  const [query, setQuery] = useState("");\n'
                            '  const [products, setProducts] = useState([]);\n'
                            '\n'
                            '  useEffect(() => {\n'
                            '    fetchProducts(query).then(setProducts);\n'
                            '  }, [query]);\n'
                            '\n'
                            '  return (\n'
                            '    <main>\n'
                            '      <input aria-label="Search" value={query} onChange={(e) => setQuery(e.target.value)} />\n'
                            '      <ul>\n'
                            '        {products.map((product) => (\n'
                            '          <li key={product.id}>{product.name}</li>\n'
                            '        ))}\n'
                            '      </ul>\n'
                            '    </main>\n'
                            '  );\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
        ],
    },
    {
        'title': 'Auth client refreshes tokens twice',
        'description': 'Three pull requests update the web auth client. Merge only the safe changes.',
        'difficulty': 'medium', 'field': 'frontend', 'language': 'typescript', 'framework': 'react',
        'source': 'https://github.com/acme/web-client',
        'files': {
            'README.md': (
                '# Web auth client\n'
                '\n'
                'Review the pull requests for the token refresh logic.\n'
                'Parallel requests must share one refresh call and tokens must stay out of persistent storage.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Share one refresh promise between callers',
                'description': 'Reuses the in-flight refresh request so parallel 401s refresh once.',
                'is_mergeable': True,
                'files': {
                    'src/tokenRefresh.ts': {
                        'content': (
                            'let refreshPromise: Promise<string> | null = null;\n'
                            '\n'
                            'export function refreshToken(): Promise<string> {\n'
                            '  if (!refreshPromise) {\n'
                            '    refreshPromise = fetch("/api/auth/refresh/", { method: "POST" })\n'
                            '      .then((response) => {\n'
                            '        if (!response.ok) throw new Error("refresh failed");\n'
                            '        return response.json();\n'
                            '      })\n'
                            '      .then((data: { accessToken: string }) => data.accessToken)\n'
                            '      .finally(() => {\n'
                            '        refreshPromise = null;\n'
                            '      });\n'
                            '  }\n'
                            '  return refreshPromise;\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                    'src/authClient.ts': {
                        'content': (
                            'import { refreshToken } from "./tokenRefresh";\n'
                            '\n'
                            'type RequestOptions = RequestInit & { retry?: boolean };\n'
                            '\n'
                            'export async function apiFetch(\n'
                            '  input: RequestInfo,\n'
                            '  init: RequestOptions = {},\n'
                            '): Promise<Response> {\n'
                            '  const response = await fetch(input, init);\n'
                            '  if (response.status !== 401 || init.retry) return response;\n'
                            '\n'
                            '  const token = await refreshToken();\n'
                            '  return apiFetch(input, {\n'
                            '    ...init,\n'
                            '    retry: true,\n'
                            '    headers: { ...init.headers, Authorization: `Bearer ${token}` },\n'
                            '  });\n'
                            '}\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Persist access tokens in localStorage',
                'description': 'Keeps tokens across reloads by writing them to browser storage.',
                'is_mergeable': False,
                'files': {
                    'src/tokenStorage.ts': {
                        'content': (
                            'export function saveToken(token: string): void {\n'
                            '  localStorage.setItem("access_token", token);\n'
                            '}\n'
                            '\n'
                            'export function loadToken(): string | null {\n'
                            '  return localStorage.getItem("access_token");\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
            {
                'title': 'Limit refresh retries to one attempt',
                'description': 'Adds a guard so a request is retried once after refreshing.',
                'is_mergeable': True,
                'files': {
                    'src/retryPolicy.ts': {
                        'content': (
                            'export function canRetry(options: { retry?: boolean }): boolean {\n'
                            '  return options.retry !== true;\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
        ],
    },
    {
        'title': 'Account page exposes API secret',
        'description': 'Two pull requests change the account settings page. Decide which one is safe to merge.',
        'difficulty': 'hard', 'field': 'frontend', 'language': 'typescript', 'framework': 'next.js',
        'source': 'https://github.com/acme/account-portal',
        'files': {
            'README.md': (
                '# Account portal\n'
                '\n'
                'Review the pull requests for the account settings page.\n'
                'The account record includes `apiSecret`, which must stay on the server.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Pass only public fields to the client form',
                'description': 'Loads account data on the server and sends safe fields as props.',
                'is_mergeable': True,
                'files': {
                    'app/account/page.tsx': {
                        'content': (
                            'import { getAccount } from "@/lib/account";\n'
                            'import { AccountForm } from "./AccountForm";\n'
                            '\n'
                            'export default async function AccountPage() {\n'
                            '  const account = await getAccount();\n'
                            '  return (\n'
                            '    <AccountForm name={account.name} email={account.email} plan={account.plan} />\n'
                            '  );\n'
                            '}\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                    'app/account/AccountForm.tsx': {
                        'content': (
                            '"use client";\n'
                            '\n'
                            'export function AccountForm({\n'
                            '  name,\n'
                            '  email,\n'
                            '  plan,\n'
                            '}: {\n'
                            '  name: string;\n'
                            '  email: string;\n'
                            '  plan: string;\n'
                            '}) {\n'
                            '  return (\n'
                            '    <form>\n'
                            '      <p>{name}</p>\n'
                            '      <p>{email}</p>\n'
                            '      <p>{plan}</p>\n'
                            '    </form>\n'
                            '  );\n'
                            '}\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
            {
                'title': 'Include API secret in the account payload',
                'description': 'Adds the server API secret to the account record for debugging.',
                'is_mergeable': False,
                'files': {
                    'lib/account.ts': {
                        'content': (
                            'export async function getAccount() {\n'
                            '  const response = await fetch("http://accounts.internal/me");\n'
                            '  const account = await response.json();\n'
                            '  return { ...account, apiSecret: process.env.ACCOUNTS_API_SECRET };\n'
                            '}\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
        ],
    },
    {
        'title': 'Compose stack starts before Postgres is ready',
        'description': 'Two pull requests change how the local stack waits for Postgres. Choose the safe one.',
        'difficulty': 'medium', 'field': 'devops', 'language': 'python', 'framework': 'django',
        'source': 'Private platform repository',
        'files': {
            'README.md': (
                '# Local stack\n'
                '\n'
                'Review the pull requests that change how the app starts with Postgres.\n'
                'The app must wait until the database accepts connections and stay on port 8000.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Wait for a healthy database before starting the app',
                'description': 'Adds a pg_isready healthcheck and waits for service_healthy.',
                'is_mergeable': True,
                'files': {
                    'docker-compose.yml': {
                        'content': (
                            'services:\n'
                            '  db:\n'
                            '    image: postgres:16\n'
                            '    environment:\n'
                            '      POSTGRES_DB: app\n'
                            '      POSTGRES_USER: app\n'
                            '      POSTGRES_PASSWORD: app\n'
                            '    healthcheck:\n'
                            '      test: ["CMD-SHELL", "pg_isready -U app -d app"]\n'
                            '      interval: 5s\n'
                            '      timeout: 5s\n'
                            '      retries: 10\n'
                            '  app:\n'
                            '    build: .\n'
                            '    depends_on:\n'
                            '      db:\n'
                            '        condition: service_healthy\n'
                            '    ports:\n'
                            '      - "8000:8000"\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Wait five seconds before starting the app',
                'description': 'Replaces the database wait with a fixed delay in the start script.',
                'is_mergeable': False,
                'files': {
                    'scripts/start.sh': {
                        'content': (
                            '#!/bin/sh\n'
                            'set -e\n'
                            'sleep 5\n'
                            'exec gunicorn config.wsgi --bind 0.0.0.0:8000\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
        ],
    },
    {
        'title': 'Deploy workflow runs on pull requests',
        'description': 'Three pull requests update deployment automation. Merge only the changes that are safe for production.',
        'difficulty': 'hard', 'field': 'devops', 'language': 'javascript', 'framework': 'next.js',
        'source': 'https://github.com/acme/shop',
        'files': {
            'README.md': (
                '# Shop deployment\n'
                '\n'
                'Review the deployment workflow pull requests.\n'
                'Production deploys must only run from main after tests pass.\n'
            ),
        },
        'pull_requests': [
            {
                'title': 'Restrict the deploy job to main branch pushes',
                'description': 'Adds a branch guard and production environment to the deploy job.',
                'is_mergeable': True,
                'files': {
                    '.github/workflows/deploy.yml': {
                        'content': (
                            'name: Deploy\n'
                            'on:\n'
                            '  push:\n'
                            '    branches: [main]\n'
                            '  pull_request:\n'
                            '\n'
                            'jobs:\n'
                            '  test:\n'
                            '    runs-on: ubuntu-latest\n'
                            '    steps:\n'
                            '      - uses: actions/checkout@v4\n'
                            '      - uses: actions/setup-node@v4\n'
                            '        with:\n'
                            '          node-version: 24\n'
                            '          cache: npm\n'
                            '      - run: npm ci\n'
                            '      - run: npm test\n'
                            '\n'
                            '  deploy:\n'
                            "    if: github.event_name == 'push' && github.ref == 'refs/heads/main'\n"
                            '    needs: test\n'
                            '    runs-on: ubuntu-latest\n'
                            '    environment: production\n'
                            '    steps:\n'
                            '      - uses: actions/checkout@v4\n'
                            '      - run: ./scripts/deploy.sh\n'
                        ),
                        'is_new': False,
                        'is_modified': True,
                    },
                },
            },
            {
                'title': 'Deploy pull requests to production',
                'description': 'Adds a workflow that deploys every pull request to production.',
                'is_mergeable': False,
                'files': {
                    '.github/workflows/deploy-preview.yml': {
                        'content': (
                            'name: Deploy preview\n'
                            'on: pull_request\n'
                            '\n'
                            'jobs:\n'
                            '  deploy:\n'
                            '    runs-on: ubuntu-latest\n'
                            '    environment: production\n'
                            '    steps:\n'
                            '      - uses: actions/checkout@v4\n'
                            '      - run: ./scripts/deploy.sh\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
            {
                'title': 'Fail the deploy script on the first error',
                'description': 'Enables strict shell error handling in the deploy script.',
                'is_mergeable': True,
                'files': {
                    'scripts/deploy.sh': {
                        'content': (
                            '#!/usr/bin/env bash\n'
                            'set -euo pipefail\n'
                            '\n'
                            'npm run build\n'
                            'npx vercel deploy --prod --token "$VERCEL_TOKEN"\n'
                        ),
                        'is_new': True,
                        'is_modified': False,
                    },
                },
            },
        ],
    },
]

COMMENTS = [
    'Took me a while to find the root cause, nice one.',
    'Is the README hint enough? I got stuck for an hour.',
    'Hidden tests are strict about edge cases, read the description carefully.',
    'This is exactly the bug we had in production last month.',
    'Solved it, but my first attempt broke another endpoint.',
    'Good practice for interviews.',
    'Would love a follow-up ticket on this topic.',
    'The difficulty label feels right.',
]

UPDATE_TITLES = [
    'Fix typo in the task description',
    'Clarify the expected response format',
    'Add a missing edge case to the README',
    'Mention the required Python version',
]


# Each entry: question text, then (choice, is_correct, explanation) with exactly one correct.
DAILY_QUESTIONS = {
    'backend': [
        ('A client retries a POST after a timeout and the order is created twice. What prevents this?', [
            ('Idempotency keys checked on the server', True, 'The server stores the key with the result and returns the same result for a repeat, so a retry cannot create a second order.'),
            ('A longer client timeout', False, 'It makes retries rarer, but a slow response can still time out and be retried.'),
            ('Switching the endpoint to PUT', False, 'The verb alone changes nothing; PUT is only idempotent if the handler replaces one known resource.'),
            ('Rate limiting the endpoint', False, 'Limits volume, not duplicates; a single retry still gets through.'),
        ]),
        ('A list endpoint runs one extra query per row to load each row\'s author. What is this called?', [
            ('The N+1 query problem', True, 'One query for the list plus one per row. Fetch the authors in the same query with a join or a batched lookup.'),
            ('A deadlock', False, 'A deadlock is two transactions waiting on each other\'s locks, not extra queries.'),
            ('A race condition', False, 'A race is about concurrent writes interleaving, not the number of queries.'),
            ('Cache stampede', False, 'That is many requests rebuilding the same expired cache entry at once.'),
        ]),
        ('Two requests read a balance, both subtract 10 and both save. The balance only dropped by 10. What fixes it?', [
            ('Do the update atomically in the database, or lock the row', True, 'An UPDATE ... SET balance = balance - 10, or SELECT ... FOR UPDATE, stops the second write from using a stale read.'),
            ('Add an index on the balance column', False, 'Indexes speed up lookups; they do not order concurrent writes.'),
            ('Cache the balance', False, 'A cache adds another stale copy and makes the lost update more likely.'),
            ('Validate the amount in the serializer', False, 'Validation checks the input, not what another request did in between.'),
        ]),
    ],
    'frontend': [
        ('A list of 10,000 rows makes the page slow to scroll. What fixes it best?', [
            ('Virtualize the list and render only visible rows', True, 'Only a few dozen DOM nodes exist at once, so layout and paint stay cheap however long the list is.'),
            ('Wrap every row in memo', False, 'Saves re-renders, but all 10,000 rows still sit in the DOM.'),
            ('Debounce the scroll handler', False, 'The cost is the size of the DOM, not the scroll events.'),
            ('Move the list into a Web Worker', False, 'Workers cannot touch the DOM, which is where the cost is.'),
        ]),
        ('A search box fires a request on every keystroke and older responses sometimes overwrite newer ones. What fixes both?', [
            ('Debounce the input and cancel or ignore stale requests', True, 'Fewer requests go out, and only the latest response is allowed to update the results.'),
            ('Cache every response', False, 'Repeats get cheaper, but a slow old response can still land last.'),
            ('Use a larger font for the results', False, 'Presentation does not change the order responses arrive in.'),
            ('Send the requests over HTTP/2', False, 'Multiplexing makes them faster, not ordered.'),
        ]),
        ('An icon-only button has no visible text. What makes it usable with a screen reader?', [
            ('An accessible name, such as aria-label', True, 'Screen readers announce the accessible name; without one the button is read as just "button".'),
            ('A title attribute only', False, 'Title is shown on hover and is not reliably announced or available on touch.'),
            ('A larger icon', False, 'Size helps sighted users, not screen reader users.'),
            ('role="img" on the icon', False, 'That names the picture, not the button, and still needs a label.'),
        ]),
    ],
    'devops': [
        ('A deploy replaces all instances at once and the service is down for a minute. What avoids the outage?', [
            ('A rolling deploy gated on readiness checks', True, 'New instances take traffic only once ready, and old ones keep serving until then.'),
            ('More CPU for each instance', False, 'Faster startup shortens the gap, but every instance still restarts at the same time.'),
            ('Deploying at night', False, 'Fewer users notice, but the outage is still there.'),
            ('A bigger load balancer', False, 'It has nothing healthy to route to while every instance is restarting.'),
        ]),
        ('A container is killed and restarted every few hours with exit code 137. What is the most likely cause?', [
            ('It ran out of its memory limit and was OOM-killed', True, '137 is 128 + 9, a SIGKILL, which is what the kernel sends when a container goes over its memory limit.'),
            ('A syntax error in the app', False, 'That would fail on start, not after hours, and usually exits with 1.'),
            ('The disk is full', False, 'A full disk causes write errors, not a SIGKILL.'),
            ('The health check is too slow', False, 'A failed health check restarts it with SIGTERM first, not straight to 137 every time.'),
        ]),
        ('Where should a production database password live for a containerised app?', [
            ('In a secret store, injected at runtime', True, 'It stays out of the image and the repo, can be rotated, and access to it can be limited and audited.'),
            ('Hard-coded in the Dockerfile', False, 'Anyone who can pull the image can read it from the layers.'),
            ('In the git repo, in a .env file', False, 'Everyone with repo access, and its history, has it forever.'),
            ('In the app\'s logs at startup', False, 'Logs are copied and kept widely, so the secret leaks.'),
        ]),
    ],
}

# Dated from a week ago to a month ahead; the API hides a day until it is today for the user.
DAILY_DAYS_BEFORE = 7
DAILY_DAYS_AFTER = 30


class Command(BaseCommand):
    help = 'Fill the database with dummy users, social accounts, tickets, update requests, comments, likes, submissions and daily questions. Safe to run more than once.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Refusing to seed: DEBUG is off.')
        password = os.getenv('SEED_PASSWORD')
        if not password:
            raise CommandError('Set SEED_PASSWORD to the password the seed users should get.')

        rng = random.Random(42)
        with transaction.atomic():
            users = self.seed_users(rng, password)
            self.seed_social_accounts(users)
            tickets = self.seed_tickets(users)
            tickets += self.seed_code_review_tickets(users)
            self.seed_updates(rng, tickets)
            self.seed_comments(rng, users, tickets)
            self.seed_submissions(rng, users, Ticket.objects.filter(status='accepted', is_code_review=False))
            self.seed_daily_questions()

        self.stdout.write(self.style.SUCCESS(
            f'Done. users={User.objects.count()} tickets={Ticket.objects.count()} '
            f'files={TicketFile.objects.count()} pull_requests={PullRequest.objects.count()} '
            f'comments={Comment.objects.count()} likes={Like.objects.count()} '
            f'submissions={Submission.objects.count()} updates={UpdateTicket.objects.count()} '
            f'social_accounts={SocialAccount.objects.count()} daily_questions={Question.objects.count()}'
        ))

    def seed_users(self, rng, password):
        existing = {user.username: user for user in User.objects.filter(username__in=USERNAMES)}
        users = []
        locations = []
        for name in USERNAMES:
            user = existing.get(name)
            if user is None:
                user = User.objects.create_user(username=name, email=f'{name}@example.com', password=password)
                locations.append(UserLocation(user=user, timezone=rng.choice(TIMEZONES)))
            users.append(user)
        UserLocation.objects.bulk_create(locations)
        return users

    def seed_social_accounts(self, users):
        desired = []
        for i, user in enumerate(users[::2]):
            desired.append((
                SocialAccount.GOOGLE if i % 2 == 0 else SocialAccount.GITHUB,
                f'seed-{user.username}',
                user,
            ))
        existing = set(
            SocialAccount.objects.filter(provider_user_id__in=[pid for _, pid, _ in desired])
            .values_list('provider', 'provider_user_id')
        )
        SocialAccount.objects.bulk_create([
            SocialAccount(provider=provider, provider_user_id=pid, user=user)
            for provider, pid, user in desired
            if (provider, pid) not in existing
        ])

    def seed_tickets(self, users):
        titles = [spec['title'] for spec in TICKETS]
        existing = {
            ticket.title: ticket
            for ticket in Ticket.objects.filter(title__in=titles)
        }
        new_tickets = []
        updated_tickets = []
        tickets = []
        for i, spec in enumerate(TICKETS):
            data = {k: v for k, v in spec.items() if k not in ('files', 'hidden', 'time_required')}
            data['time_required'] = spec.get('time_required', TIME_REQUIRED[spec['difficulty']])
            ticket = existing.get(data['title'])
            if ticket is None:
                status = 'pending' if i == len(TICKETS) - 1 else 'accepted'
                ticket = Ticket(**data, status=status, created_by=users[i % len(users)])
                new_tickets.append(ticket)
            else:
                for field, value in data.items():
                    setattr(ticket, field, value)
                updated_tickets.append(ticket)
            tickets.append(ticket)
        Ticket.objects.bulk_create(new_tickets)
        if updated_tickets:
            Ticket.objects.bulk_update(updated_tickets, [
                'title', 'description', 'difficulty', 'field', 'language', 'framework', 'time_required',
            ])
        TicketFile.objects.filter(ticket_id__in=[ticket.pk for ticket in updated_tickets]).delete()
        files = []
        for spec, ticket in zip(TICKETS, tickets):
            files.extend(
                [TicketFile(ticket=ticket, directory=d, content=c) for d, c in spec['files'].items()]
                + [TicketFile(ticket=ticket, directory=d, content=c, is_hidden=True) for d, c in spec['hidden'].items()]
            )
        TicketFile.objects.bulk_create(files)
        return tickets

    def seed_code_review_tickets(self, users):
        titles = [spec['title'] for spec in CODE_REVIEW_TICKETS]
        existing = {
            ticket.title: ticket
            for ticket in Ticket.objects.filter(title__in=titles)
        }
        new_tickets = []
        updated_tickets = []
        tickets = []
        for i, spec in enumerate(CODE_REVIEW_TICKETS):
            data = {
                k: v for k, v in spec.items()
                if k not in ('files', 'pull_requests', 'time_required')
            }
            data['is_code_review'] = True
            data['time_required'] = spec.get('time_required', TIME_REQUIRED[spec['difficulty']])
            ticket = existing.get(data['title'])
            if ticket is None:
                ticket = Ticket(**data, status='accepted', created_by=users[i % len(users)])
                new_tickets.append(ticket)
            else:
                for field, value in data.items():
                    setattr(ticket, field, value)
                updated_tickets.append(ticket)
            tickets.append(ticket)
        Ticket.objects.bulk_create(new_tickets)
        if updated_tickets:
            Ticket.objects.bulk_update(updated_tickets, [
                'title', 'description', 'difficulty', 'field', 'language', 'framework',
                'source', 'time_required', 'is_code_review',
            ])
        existing_ids = [ticket.pk for ticket in updated_tickets]
        TicketFile.objects.filter(ticket_id__in=existing_ids).delete()
        PullRequest.objects.filter(ticket_id__in=existing_ids).delete()
        files = []
        pull_requests = []
        pr_files = []
        for spec, ticket in zip(CODE_REVIEW_TICKETS, tickets):
            files.extend(
                TicketFile(ticket=ticket, directory=directory, content=content)
                for directory, content in spec['files'].items()
            )
            for pr_spec in spec['pull_requests']:
                pull_request = PullRequest(
                    ticket=ticket,
                    title=pr_spec['title'],
                    description=pr_spec['description'],
                    is_mergeable=pr_spec['is_mergeable'],
                )
                pull_requests.append(pull_request)
                pr_files.append((pr_spec, ticket, pull_request))
        PullRequest.objects.bulk_create(pull_requests)
        for pr_spec, ticket, pull_request in pr_files:
            files.extend(
                TicketFile(
                    ticket=ticket,
                    pull_request=pull_request,
                    directory=directory,
                    content=file_spec['content'],
                    is_new=file_spec.get('is_new', False),
                    is_modified=file_spec.get('is_modified', False),
                )
                for directory, file_spec in pr_spec['files'].items()
            )
        TicketFile.objects.bulk_create(files)
        return tickets

    def seed_updates(self, rng, tickets):
        readmes = {
            ticket_file.ticket_id: ticket_file
            for ticket_file in TicketFile.objects.filter(ticket__in=tickets, directory='README.md')
        }
        updates = []
        for ticket in tickets:
            readme = readmes[ticket.pk]
            for _ in range(rng.randint(0, 2)):
                title = rng.choice(UPDATE_TITLES)
                updates.append(UpdateTicket(
                    title=title,
                    ticket=ticket,
                    ticket_file=readme,
                    new_content=f'{readme.content}\n{title}.\n',
                    status=rng.choice(['pending', 'accepted', 'rejected']),
                ))
        UpdateTicket.objects.bulk_create(updates)

    def seed_comments(self, rng, users, tickets):
        commented_ticket_ids = set(
            Comment.objects.filter(ticket__in=tickets, user__in=users).values_list('ticket_id', flat=True)
        )
        comments = []
        likes = []
        for ticket in tickets:
            if ticket.pk in commented_ticket_ids:
                continue
            for author in rng.sample(users, rng.randint(1, 4)):
                comment = Comment(
                    user=author,
                    ticket=ticket,
                    text=rng.choice(COMMENTS),
                )
                likers = rng.sample([u for u in users if u != author], rng.randint(0, 5))
                comment.like_count = len(likers)
                comments.append(comment)
                likes.extend(Like(user=u, comment=comment) for u in likers)
        Comment.objects.bulk_create(comments)
        Like.objects.bulk_create(likes)

    def seed_submissions(self, rng, users, tickets):
        tickets = list(tickets)
        now = timezone.now()
        users_with_submissions = set(
            Submission.objects.filter(user__in=users).values_list('user_id', flat=True).distinct()
        )
        entries = []
        for user in users:
            if user.pk in users_with_submissions:
                continue
            for _ in range(rng.randint(5, 30)):
                status = rng.choices(['done', 'failed', 'pending'], weights=[80, 15, 5])[0]
                submission = Submission(
                    user=user,
                    ticket=rng.choice(tickets),
                    status=status,
                    ticket_score=rng.choice([0, 25, 50, 75, 100]) if status == 'done' else 0,
                    error_message='Container timed out' if status == 'failed' else None,
                )
                created_at = now - timedelta(days=rng.randint(0, 364), hours=rng.randint(0, 23))
                entries.append((submission, created_at))
        submissions = [submission for submission, _ in entries]
        Submission.objects.bulk_create(submissions)
        if submissions:
            for submission, created_at in entries:
                submission.created_at = created_at
            Submission.objects.bulk_update(submissions, ['created_at'])

    def seed_daily_questions(self):
        today = timezone.localdate()
        start = today - timedelta(days=DAILY_DAYS_BEFORE)
        end = today + timedelta(days=DAILY_DAYS_AFTER)
        existing = set(
            Question.objects.filter(date__range=(start, end)).values_list('date', 'domain')
        )
        questions = []
        choices = []
        for offset in range(-DAILY_DAYS_BEFORE, DAILY_DAYS_AFTER + 1):
            day = today + timedelta(days=offset)
            for domain, pool in DAILY_QUESTIONS.items():
                if (day, domain) in existing:
                    continue
                text, options = pool[day.toordinal() % len(pool)]
                question = Question(date=day, domain=domain, text=text)
                questions.append(question)
                choices.extend(
                    Choice(question=question, text=c, is_correct=ok, description=d)
                    for c, ok, d in options
                )
        Question.objects.bulk_create(questions)
        Choice.objects.bulk_create(choices)
