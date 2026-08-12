from django import template

register = template.Library()


@register.filter(name="status_class")
def status_class(value):
    """
    Turn a status value like 'time out' or 'Yet To Scheduled' into a safe
    CSS class suffix, e.g. 'time-out' / 'yet-to-scheduled', so status chips
    can be styled consistently across every list page.
    """
    if not value:
        return "unknown"
    return str(value).strip().lower().replace(" ", "-")


@register.filter(name="get_item")
def get_item(mapping, key):
    """Dict lookup by a variable key — Django templates only support
    dot-lookup with a literal key, so this fills the gap for cases like
    looping over a field list and looking up each field's current value
    in a separate dict (the customization panel's style-toggle checklist)."""
    try:
        return mapping.get(key)
    except AttributeError:
        return None
