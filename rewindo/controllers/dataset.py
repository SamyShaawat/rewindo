"""Record the bulk edits of a user where the web client enters the server.

Only there, so that write() calls made by Odoo itself are never recorded.
"""

from functools import partial

from odoo import http
from odoo.http import request

from odoo.addons.web.controllers.dataset import DataSet

from ..models.recorder import recording
from ..models.rules import is_excluded_model

RECORDED_METHODS = {
    "web_save": "edit",
    "web_save_multi": "edit",
    # PORT: 18.0 saves a bulk edit with write()
    "write": "edit",
    "action_archive": "archive",
    "action_unarchive": "unarchive",
}


def _is_bulk(model, args):
    """Whether the call is on several records of a model that is recorded."""
    return (
        model in request.env
        and isinstance(args, list)
        and bool(args)
        and isinstance(args[0], list)
        and len(args[0]) > 1
        and not is_excluded_model(request.env[model])
    )


class RewindoDataSet(DataSet):
    @http.route()
    def call_kw(self, model, method, args, kwargs, path=None):
        call = partial(super().call_kw, model, method, args, kwargs, path=path)
        kind = RECORDED_METHODS.get(method)
        if not kind or not _is_bulk(model, args):
            return call()
        # the call's context holds the companies the user works in
        context = {**request.env.context, **(kwargs.get("context") or {})}
        env = request.env(context=context)
        with recording(env, model) as rec:
            result = call()
            rec.save(env, kind)
            return result
