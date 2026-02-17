from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import os

class AudioBook(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='audiobooks')
    title = models.CharField(max_length=255)
    input_text = models.TextField()
    audio_file = models.FileField(upload_to='audiobooks/')
    created_at = models.DateTimeField(auto_now_add=True)
    is_public = models.BooleanField(default=False)
    share_slug = models.SlugField(unique=True, blank=True, null=True)

    def save(self, *args, **kwargs):
        if not self.share_slug:
            import uuid
            self.share_slug = str(uuid.uuid4())[:12]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']

class UserProfile(models.Model):
    TIER_CHOICES = (
        ('free', 'Free'),
        ('pro', 'Pro'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    subscription_tier = models.CharField(max_length=10, choices=TIER_CHOICES, default='free')
    conversions_today = models.PositiveIntegerField(default=0)
    last_conversion_date = models.DateField(default=timezone.now)

    def reset_daily_limit_if_new_day(self):
        current_date = timezone.now().date()
        last_date = self.last_conversion_date
        
        # Ensure we are comparing dates, not datetimes
        if hasattr(last_date, 'date'):
            last_date = last_date.date()
            
        if last_date < current_date:
            self.conversions_today = 0
            self.last_conversion_date = current_date
            self.save()

    def __str__(self):
        return f"{self.user.username}'s Profile"
