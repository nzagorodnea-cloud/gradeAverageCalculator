"""Tiny OpenAPI schema and Swagger UI views for the project."""

from __future__ import annotations

from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse

OPENAPI_SCHEMA: dict[str, Any] = {
    "openapi": "3.0.3",
    "info": {
        "title": "Grade Project API",
        "version": "1.0.0",
        "description": (
            "Django service for student grade tracking, grade editing, "
            "and average score forecasting."
        ),
    },
    "servers": [{"url": "/"}],
    "tags": [
        {"name": "Students", "description": "Student pages and mutations"},
        {"name": "Grades", "description": "Grade editing endpoints"},
        {"name": "Forecast", "description": "Forecast form endpoint"},
    ],
    "paths": {
        "/": {
            "get": {
                "tags": ["Students"],
                "summary": "Show student list",
                "responses": {
                    "200": {
                        "description": "HTML page with students and averages",
                        "content": {"text/html": {"schema": {"type": "string"}}},
                    }
                },
            },
            "post": {
                "tags": ["Students"],
                "summary": "Create a student",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/x-www-form-urlencoded": {
                            "schema": {
                                "type": "object",
                                "required": ["name"],
                                "properties": {"name": {"type": "string"}},
                            }
                        }
                    },
                },
                "responses": {
                    "302": {"description": "Redirect back to the student list"}
                },
            },
        },
        "/students/{id}/": {
            "get": {
                "tags": ["Students"],
                "summary": "Show student detail page",
                "parameters": [
                    {
                        "name": "id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "integer"},
                    }
                ],
                "responses": {
                    "200": {
                        "description": "HTML page with grades and forecast form",
                        "content": {"text/html": {"schema": {"type": "string"}}},
                    },
                    "404": {"description": "Student not found"},
                },
            },
            "post": {
                "tags": ["Forecast"],
                "summary": "Save grade table or build forecast",
                "parameters": [
                    {
                        "name": "id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "integer"},
                    }
                ],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/x-www-form-urlencoded": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "action": {
                                        "type": "string",
                                        "enum": ["save_grades", "forecast"],
                                    },
                                    "desired_avg": {
                                        "type": "number",
                                        "minimum": 2,
                                        "maximum": 5,
                                    },
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "200": {"description": "Forecast HTML page"},
                    "302": {"description": "Redirect after saving grades"},
                    "404": {"description": "Student not found"},
                },
            },
        },
        "/students/{id}/delete/": {
            "post": {
                "tags": ["Students"],
                "summary": "Delete a student",
                "parameters": [
                    {
                        "name": "id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "integer"},
                    }
                ],
                "responses": {
                    "302": {"description": "Redirect back to the student list"},
                    "404": {"description": "Student not found"},
                },
            }
        },
        "/students/{id}/grade/": {
            "post": {
                "tags": ["Grades"],
                "summary": "Create or update one grade via AJAX",
                "parameters": [
                    {
                        "name": "id",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "integer"},
                    }
                ],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/x-www-form-urlencoded": {
                            "schema": {
                                "type": "object",
                                "required": ["subject_id", "term", "value"],
                                "properties": {
                                    "subject_id": {"type": "integer"},
                                    "term": {
                                        "type": "integer",
                                        "minimum": 1,
                                        "maximum": 4,
                                    },
                                    "value": {
                                        "type": "number",
                                        "minimum": 2,
                                        "maximum": 5,
                                    },
                                    "is_predicted": {
                                        "type": "boolean",
                                        "default": False,
                                    },
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Updated grade and recalculated totals",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "$ref": "#/components/schemas/GradeUpdateResponse"
                                }
                            }
                        },
                    },
                    "400": {"description": "Invalid grade data"},
                    "404": {"description": "Student or subject not found"},
                },
            }
        },
        "/swagger.json": {
            "get": {
                "tags": ["Swagger"],
                "summary": "OpenAPI JSON schema",
                "responses": {
                    "200": {
                        "description": "OpenAPI schema",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
    },
    "components": {
        "schemas": {
            "GradeUpdateResponse": {
                "type": "object",
                "required": [
                    "success",
                    "value",
                    "is_predicted",
                    "subject_final",
                    "overall_avg",
                    "max_avg",
                ],
                "properties": {
                    "success": {"type": "boolean"},
                    "value": {"type": "number"},
                    "is_predicted": {"type": "boolean"},
                    "subject_final": {"type": "integer"},
                    "overall_avg": {"type": "number"},
                    "max_avg": {"type": "number"},
                },
            }
        }
    },
}


def swagger_json(request: HttpRequest) -> JsonResponse:
    """Return the OpenAPI schema as JSON."""
    return JsonResponse(OPENAPI_SCHEMA)


def swagger_ui(request: HttpRequest) -> HttpResponse:
    """Render Swagger UI for the local OpenAPI schema."""
    html = """
<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Grade Project Swagger</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
  <style>
    body { margin: 0; background: #0b1220; }
    .swagger-ui .topbar { display: none; }
  </style>
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    window.onload = () => {
      window.ui = SwaggerUIBundle({
        url: "/swagger.json",
        dom_id: "#swagger-ui",
        deepLinking: true,
        presets: [SwaggerUIBundle.presets.apis],
        layout: "BaseLayout"
      });
    };
  </script>
</body>
</html>
"""
    return HttpResponse(html, content_type="text/html; charset=utf-8")
