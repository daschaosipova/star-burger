from django.db import models
from django.utils import timezone


class Place(models.Model):
    address = models.CharField(
        "адрес",
        max_length=200,
        unique=True,
    )
    lat = models.FloatField("широта", null=True)
    lon = models.FloatField("долгота", null=True)
    requested_at = models.DateTimeField(
        "дата запроса",
        default=timezone.now,
        db_index=True,
    )

    class Meta:
        verbose_name = "место"
        verbose_name_plural = "места"

    def __str__(self):
        return self.address
