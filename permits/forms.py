from html import escape
import json

from django import forms
from django.utils.safestring import mark_safe

from .models import EPermit

SCRIPT = """
(function () {
  var root = document.currentScript.parentElement;
  var items = root.querySelector(".precautions-items");
  root.querySelector(".add-precaution").addEventListener("click", function () {
    var row = document.createElement("div");
    row.className = "precaution-row";
    row.style.marginBottom = "6px";
    var input = document.createElement("input");
    input.type = "text";
    input.name = __NAME__;
    input.maxLength = 255;
    input.style.width = "60%";
    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove-precaution";
    remove.textContent = "Remove";
    remove.style.marginLeft = "6px";
    row.appendChild(input);
    row.appendChild(remove);
    items.appendChild(row);
    input.focus();
  });
  items.addEventListener("click", function (e) {
    if (e.target.classList.contains("remove-precaution")) {
      e.target.parentElement.remove();
    }
  });
})();
"""


def _extra_rows(name, items):
    return "".join(
        '<div class="precaution-row" style="margin-bottom:6px">'
        f'<input type="text" name="{escape(name)}" value="{escape(item)}" '
        'maxlength="255" style="width:60%">'
        '<button type="button" class="remove-precaution" style="margin-left:6px">Remove</button>'
        "</div>"
        for item in items
    )


class PrecautionsWidget(forms.Widget):
    """A list of free texts: one text input per item and a "+ Add" button."""

    def value_from_datadict(self, data, files, name):
        return data.getlist(name)

    def value_omitted_from_data(self, data, files, name):
        return False  # an empty list is a real value, not a missing field

    def render(self, name, value, attrs=None, renderer=None):
        items = [str(v) for v in value] if isinstance(value, (list, tuple)) else []
        if not items:
            items = [""]
        script = SCRIPT.replace("__NAME__", json.dumps(name))
        return mark_safe(
            '<div class="precautions-widget">'
            f'<div class="precautions-items">{_extra_rows(name, items)}</div>'
            '<button type="button" class="add-precaution">+ Add</button>'
            f"<script>{script}</script>"
            "</div>"
        )


class FreeTextListField(forms.Field):
    """A list of free-text items. Duplicates are kept, empty items are dropped."""
    widget = PrecautionsWidget

    def to_python(self, value):
        return [v.strip() for v in (value or []) if v and v.strip()]


class ChecklistWithExtrasWidget(forms.Widget):
    """Predefined options as checkboxes, plus a "+ Add" button for free-text extras.

    locked=True: every option is shown checked and cannot be unchecked.
    allow_extras=False: no add button.
    """

    def __init__(self, choices, locked=False, allow_extras=True, attrs=None):
        super().__init__(attrs)
        self.choices = list(choices)
        self.locked = locked
        self.allow_extras = allow_extras

    def value_from_datadict(self, data, files, name):
        return data.getlist(name) + data.getlist(f"{name}_extra")

    def value_omitted_from_data(self, data, files, name):
        return False  # nothing ticked and no extras means an empty list

    def render(self, name, value, attrs=None, renderer=None):
        values = [str(v) for v in value] if isinstance(value, (list, tuple)) else []
        codes = {code for code, _ in self.choices}
        selected = {v for v in values if v in codes}
        extras = [v for v in values if v not in codes]

        boxes = []
        for code, label in self.choices:
            if self.locked:
                # disabled boxes are not submitted, so a hidden input carries the value
                boxes.append(
                    '<label style="display:block;margin-bottom:4px">'
                    '<input type="checkbox" checked disabled> '
                    f"{escape(str(label))}</label>"
                    f'<input type="hidden" name="{escape(name)}" value="{escape(code)}">'
                )
            else:
                checked = " checked" if code in selected else ""
                boxes.append(
                    '<label style="display:block;margin-bottom:4px">'
                    f'<input type="checkbox" name="{escape(name)}" value="{escape(code)}"{checked}> '
                    f"{escape(str(label))}</label>"
                )

        html = f'<div class="precautions-widget">{"".join(boxes)}'
        if self.allow_extras:
            extra_name = f"{name}_extra"
            script = SCRIPT.replace("__NAME__", json.dumps(extra_name))
            html += (
                '<div style="margin-top:8px"><strong>Other:</strong></div>'
                f'<div class="precautions-items">{_extra_rows(extra_name, extras)}</div>'
                '<button type="button" class="add-precaution">+ Add</button>'
                f"<script>{script}</script>"
            )
        return mark_safe(html + "</div>")


class ChecklistWithExtrasField(forms.Field):
    """List field: ticked option codes + free-text extras, all in one list."""

    def __init__(self, choices, locked=False, allow_extras=True, **kwargs):
        kwargs.setdefault("widget", ChecklistWithExtrasWidget(choices, locked, allow_extras))
        super().__init__(**kwargs)

    def to_python(self, value):
        return [v.strip() for v in (value or []) if v and v.strip()]


class EPermitForm(forms.ModelForm):
    other_precautions = FreeTextListField(required=False)

    class Meta:
        model = EPermit
        fields = ["start_expected", "end_expected", "work_area", "job_description"]
        widgets = {
            "start_expected": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "end_expected": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "job_description": forms.Textarea(attrs={"rows": 4}),
        }