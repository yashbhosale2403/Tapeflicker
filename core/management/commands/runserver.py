from channels.routing import get_default_application
from daphne.management.commands.runserver import Command as DaphneCommand


class Command(DaphneCommand):
    """Let WhiteNoise serve static files, as in production.

    Daphne's own static handler ignores Range requests, so videos can't seek.
    """

    def get_application(self, options):
        return get_default_application()
