# Update

We are constantly releasing new features, fixing bugs, and improving things. Fortunately, upgrading to the latest version is easy. 

## Native setup

In case you are using Nezuko on a native setup, upgrading is done via PIP:
```
pip install -U nezuko
```

::: warning
Sometimes pip doesn't upgrade to the latest version on the first time running the above command. To make sure you're running the latest release, check out the latest version number on [PyPi](https://pypi.org/project/nezuko/), and then make sure you see that version in `pip show nezuko` output.
:::

## Docker setup

If you are using Nezuko via [Docker](./docker.md), while inside the `docker` directory, run the below commands:
```sh
# in case the containers are still running:
docker compose stop
# to fetch the latest version
docker compose pull
# to start the containers again with the latest version
docker compose up -d
```

## Live Trade Plugin
If you installed the plugin using the [Docker](./docker.md) setup, then updating Nezuko itself as mentioned above will also update the plugin. 

If you installed the plugin via a [native setup](/docs/livetrade.html#_2-native-environment-setups), first delete the already installed version, and then reinstall it using the below command:
```sh
# delete the already installed version
pip uninstall nezuko-live -y
# install the latest version
nezuko install-live
```
