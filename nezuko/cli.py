import time

import click
from importlib.metadata import version, PackageNotFoundError
import uvicorn

import nezuko.helpers as nh
from nezuko.services.multiprocessing import process_manager
from nezuko.services.web import fastapi_app


try:
    __version__ = version("nezuko")
except PackageNotFoundError:
    __version__ = "unknown"

@click.group()
@click.version_option(__version__)
def cli() -> None:
    """CLI entrypoint for Nezuko."""
    pass


@cli.command()
@click.option(
    "--strict/--no-strict",
    default=True,
    help="Default is the strict mode which will raise an exception if the values for license is not set.",
)
def install_live(strict: bool) -> None:
    """Install and configure the live trading plugin."""
    from nezuko.services.installer import install

    install(is_live_plugin_already_installed=nh.has_live_trade_plugin(), strict=strict)


@cli.command()
def run() -> None:
    """Start the Nezuko application server."""
    # Display welcome message
    welcome_message = """
███╗   ██╗███████╗███████╗██╗   ██╗██╗  ██╗ ██████╗ 
████╗  ██║██╔════╝╚══███╔╝██║   ██║██║ ██╔╝██╔═══██╗
██╔██╗ ██║█████╗    ███╔╝ ██║   ██║█████╔╝ ██║   ██║
██║╚██╗██║██╔══╝   ███╔╝  ██║   ██║██╔═██╗ ██║   ██║
██║ ╚████║███████╗███████╗╚██████╔╝██║  ██╗╚██████╔╝
╚═╝  ╚═══╝╚══════╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ 
                                                       
    """
    print(welcome_message)
    print(f"Main Framework Version: {__version__}")

    # Check if nezuko-live is installed and display its version
    if nh.has_live_trade_plugin():
        try:
            from nezuko_live.version import __version__ as live_version

            print(f"Live Plugin Version: {live_version}")
        except ImportError:
            pass

    nh.validate_cwd()

    print("")

    # run all the db migrations
    from nezuko.services.migrator import run as run_migrations
    import peewee

    try:
        run_migrations()
    except peewee.OperationalError:
        sleep_seconds = 10
        print(f"Database wasn't ready. Sleep for {sleep_seconds} seconds and try again.")
        time.sleep(sleep_seconds)
        run_migrations()

    # Install Python Language Server if needed
    try:
        from nezuko.services.lsp import install_lsp_server

        install_lsp_server()
    except Exception as e:
        print(nh.color(f"Error installing Python Language Server: {str(e)}", "red"))
        pass

    # read port from .env file, if not found, use default
    from nezuko.services.env import ENV_VALUES

    if "APP_PORT" in ENV_VALUES:
        port = int(ENV_VALUES["APP_PORT"])
    else:
        port = 9900

    if "APP_HOST" in ENV_VALUES:
        host = ENV_VALUES["APP_HOST"]
    else:
        host = "127.0.0.1"

    # run the lsp server
    try:
        from nezuko.services.lsp import run_lsp_server

        run_lsp_server()
    except Exception as e:
        print(nh.color(f"Error running Python Language Server: {str(e)}", "red"))
        pass

    # run the main application
    process_manager.flush()
    uvicorn.run(fastapi_app, host=host, port=port, log_level="info")

