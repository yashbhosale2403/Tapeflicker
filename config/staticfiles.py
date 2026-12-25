from django.contrib.staticfiles.storage import ManifestStaticFilesStorage


class NamedByContentStorage(ManifestStaticFilesStorage):
    """
    Puts a fingerprint of the content in each file name (style.css -> style.1a2b3c.css), so a
    browser can keep a file for good and still gets the new one as soon as it changes.
    Videos keep their names: they are large, and copies would double the size of the site.
    """
    PLAIN = 'videos/'

    def post_process(self, paths, dry_run=False, **options):
        paths = {name: where for name, where in paths.items() if not name.replace('\\', '/').startswith(self.PLAIN)}
        yield from super().post_process(paths, dry_run, **options)

    def stored_name(self, name):
        if name.startswith(self.PLAIN):
            return name
        try:
            return super().stored_name(name)
        except ValueError:  # Not collected: a missing picture must not take the page down
            return name
