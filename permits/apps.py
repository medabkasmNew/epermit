from django.apps import AppConfig


class PermitsConfig(AppConfig):
    name = 'permits'
    def ready(self):
        from . import signals  # noqa: F401