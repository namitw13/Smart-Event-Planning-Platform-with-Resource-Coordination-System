from django.contrib import admin
from mapbox_location_field.admin import MapAdmin

from .models import (
    EventCategory,
    Event,
    JobCategory,
    EventJobCategoryLinking,
    EventMember,
    EventUserWishList,
    UserCoin,
    UserProfile,
    Notification,
    ConnectionRequest,
    UserPreference,
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'full_name', 'created_date')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__email', 'full_name')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'notif_type', 'is_read', 'created_date')
    list_filter = ('notif_type', 'is_read')
    search_fields = ('title', 'user__username')


@admin.register(ConnectionRequest)
class ConnectionRequestAdmin(admin.ModelAdmin):
    list_display = ('request_type', 'from_user', 'to_user', 'related_event', 'status', 'created_date')
    list_filter = ('request_type', 'status')
    search_fields = ('from_user__username', 'to_user__username')


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'theme', 'accent', 'density', 'sidebar_collapsed')
    list_filter = ('theme', 'accent', 'density')


admin.site.register(EventCategory)
admin.site.register(Event, MapAdmin)
admin.site.register(JobCategory)
admin.site.register(EventJobCategoryLinking)
admin.site.register(EventMember)
admin.site.register(EventUserWishList)
admin.site.register(UserCoin)
