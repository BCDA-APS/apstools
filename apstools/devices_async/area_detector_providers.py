"""Filename and path providers for ophyd-async Area Detector writers."""

from pathlib import PurePath
from urllib.parse import urlsplit

from ophyd_async.core import FilenameProvider
from ophyd_async.core import PathInfo
from ophyd_async.core import PathProvider


def reroot_path_uri(ioc_path: str | PurePath, ioc_root: str | PurePath, client_uri: str) -> str:
    """Map an IOC path below ``ioc_root`` into a client URI root."""
    path = PurePath(ioc_path)
    root = PurePath(ioc_root)
    relative = path.relative_to(root)
    parsed = urlsplit(client_uri)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Client URI must have a scheme and host: {client_uri!r}")
    root_uri = parsed.path.rstrip("/")
    suffix = relative.as_posix() if str(relative) != "." else ""
    return f"{parsed.scheme}://{parsed.netloc}{root_uri}/{suffix}/"


class ADPathProvider(PathProvider):
    """Provide Area Detector path information from configured roots."""

    def __init__(
        self,
        filename_provider: FilenameProvider,
        directory_path: PurePath,
        directory_uri: str,
        create_dir_depth: int = 0,
    ) -> None:
        self.filename_provider = filename_provider
        self.directory_path = PurePath(directory_path)
        self.directory_uri = directory_uri.rstrip("/") + "/"
        self.create_dir_depth = create_dir_depth

    def __call__(self, device_name: str | None = None) -> PathInfo:
        """Return the configured IOC path and client URI."""
        return PathInfo(
            directory_path=self.directory_path,
            directory_uri=self.directory_uri,
            filename=self.filename_provider(device_name),
            create_dir_depth=self.create_dir_depth,
        )


class ADStaticFilenameProvider(FilenameProvider):
    """Return one configured Area Detector filename."""

    def __init__(self, filename: str) -> None:
        self.filename = filename

    def __call__(self, device_name: str | None = None) -> str:
        """Return the configured filename."""
        return self.filename
