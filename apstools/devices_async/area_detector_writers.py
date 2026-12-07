"""Configurable writers for ophyd-async Area Detector devices."""

from collections.abc import Callable
from pathlib import PurePath

from ophyd_async.epics import adcore

from .area_detector_providers import ADPathProvider


WRITER_FACTORIES = {
    "hdf": adcore.ADWriterFactory.hdf,
    "jpeg": adcore.ADWriterFactory.jpeg,
    "tiff": adcore.ADWriterFactory.tiff,
}


def writer_factory(
    writer_name: str,
    path_provider: ADPathProvider,
    *,
    writer_suffix: str | None = None,
    datakey_suffix: str = "",
    array_description=None,
) -> adcore.ADWriterFactory:
    """Create a standard ophyd-async Area Detector writer factory."""
    try:
        factory = WRITER_FACTORIES[writer_name]
    except KeyError as exc:
        raise ValueError(f"Unknown writer name: {writer_name!r}") from exc
    kwargs = {
        "path_provider": path_provider,
        "datakey_suffix": datakey_suffix,
        "array_description": array_description,
    }
    if writer_suffix is not None:
        kwargs["writer_suffix"] = writer_suffix
    return factory(**kwargs)


def writer_factories(
    specs: dict[str, dict],
    *,
    directory_path: PurePath | None = None,
    directory_uri: str | None = None,
    filename_provider=None,
) -> list[adcore.ADWriterFactory]:
    """Build writer factories from named specifications."""
    if directory_path is None:
        if specs:
            raise ValueError("A directory path is required for writer specifications")
        return []
    if directory_uri is None:
        raise ValueError("A directory URI is required with a directory path")
    if filename_provider is None:
        from .area_detector_providers import ADStaticFilenameProvider

        filename_provider = ADStaticFilenameProvider("image")
    path_provider = ADPathProvider(
        filename_provider,
        directory_path,
        directory_uri,
    )
    factories = []
    for name, options in specs.items():
        if not isinstance(options, dict):
            raise ValueError(f"Writer specification must be a dict: {name!r}")
        options = dict(options)
        options.pop("type", None)
        factories.append(writer_factory(name, path_provider, **options))
    return factories
