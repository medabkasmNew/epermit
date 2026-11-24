from django.db.models.signals import post_delete, post_save

from .models import TYPE_MODELS, sync_epermit_type


def _sync(sender, instance, **kwargs):
    sync_epermit_type(instance.epermit_id)


for model in TYPE_MODELS.values():
    post_save.connect(_sync, sender=model)
    post_delete.connect(_sync, sender=model)