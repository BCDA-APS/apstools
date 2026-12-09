# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

from importlib.metadata import version
import json
import pathlib
import sys
import tomllib

sys.path.insert(0, str(pathlib.Path().absolute().parent.parent))
import apstools  # noqa

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

root_path = pathlib.Path(__file__).parent.parent.parent

with open(root_path / "pyproject.toml", "rb") as fp:
    toml = tomllib.load(fp)
metadata = toml["project"]

gh_org = "BCDA-APS"
project = metadata["name"]
copyright = toml["tool"]["copyright"]["copyright"]
author = metadata["authors"][0]["name"]
description = metadata["description"]
rst_prolog = f".. |author| replace:: {author}"
extlinks = {
    "issue": (f"https://github.com/{gh_org}/{project}/issues/%s", "issue %s"),
}
github_url = f"https://github.com/{gh_org}/{project}"

# -- Special handling for version numbers ------------------------------------
# https://github.com/pypa/setuptools_scm#usage-from-sphinx

release = version(project)
version = ".".join(release.split(".")[:2])

# fmt: off
switcher_file = "_static/switcher.json"
switcher_json_url = (
    "https://raw.githubusercontent.com/"
    f"{gh_org}/{project}/"
    "main/docs/source"
    f"/{switcher_file}"
)
with open(switcher_file) as fp:
    switcher_version_list = [
        v["version"]  # to match with ``release`` (above)
        for v in json.load(fp)
    ]
# fmt: on

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = """
    IPython.sphinxext.ipython_console_highlighting
    IPython.sphinxext.ipython_directive
    autoapi.extension
    sphinx.ext.autodoc
    sphinx.ext.coverage
    sphinx.ext.extlinks
    sphinx.ext.githubpages
    sphinx.ext.inheritance_diagram
    sphinx.ext.mathjax
    sphinx.ext.todo
    sphinx.ext.viewcode
    nbsphinx
    myst_nb
    sphinx_design
""".split()
myst_enable_extensions = ["colon_fence"]

templates_path = ["_templates"]
source_suffix = [".rst", ".md"]
exclude_patterns = ["**.ipynb_checkpoints"]

myst_enable_extensions = ["colon_fence"]
# myst-nb notebook execution when building docs
nb_execution_mode = "off"

today_fmt = "%Y-%m-%d %H:%M"

# -- autoapi configuration ---------------------------------------------------
# https://sphinx-autoapi.readthedocs.io/en/latest/reference/config.html

autoapi_dirs = ["../../apstools"]
autoapi_root = "api/autoapi"  # nested inside the existing api/ section
autoapi_add_toctree_entry = False  # added manually to api/index.rst
autoapi_ignore = [
    "**/tests/**",
    "**/test_*.py",
    "**/conftest.py",
    "**/_version.py",
]
autoapi_options = [
    "members",
    "undoc-members",
    "show-inheritance",
]
autoapi_member_order = "alphabetical"
autoapi_template_dir = "_templates/autoapi"

# AutoAPI cannot resolve intentional package re-export cycles. Keep all other
# Sphinx warnings fatal in CI while avoiding noise from this resolver limit.
suppress_warnings = ["autoapi.python_import_resolution"]


def autoapi_skip_member(app, what, name, obj, skip, options):
    """Skip logger instances from the autoapi output."""
    if what == "data" and name.endswith(".logger"):
        return True
    return skip


def setup(app):
    app.connect("autoapi-skip-member", autoapi_skip_member)


html_css_files = [
    "css/custom.css",
]
html_static_path = ["_static"]
html_theme = "pydata_sphinx_theme"
html_title = f"{project} {version}"
html_context = {
    "github_user": "BCDA-APS",
    "github_repo": "apstools",
    "github_version": "main",
    "doc_path": "docs",
}

# fmt: off
html_theme_options = {
    "github_url": "https://github.com/BCDA-APS/apstools",
    "navbar_start": ["navbar-logo", "version-switcher"],
    "switcher": {
        "json_url": switcher_json_url,
        "version_match":
            release
            if release in switcher_version_list
            else "dev",
    }
}
# fmt: on
