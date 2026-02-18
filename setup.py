from setuptools import setup, find_packages

# also change in version.py
VERSION = "1.13.1"
DESCRIPTION = "A trading framework for cryptocurrencies"
with open("requirements.txt", "r", encoding="utf-8") as f:
    REQUIRED_PACKAGES = f.read().splitlines()

with open("README.md", "r", encoding="utf-8") as f:
    LONG_DESCRIPTION = f.read()

setup(
    name='nezuko',
    version=VERSION,
    author="Saleh Mir",
    author_email="saleh@nezuko.trade",
    packages=find_packages(),
    description=DESCRIPTION,
    long_description=LONG_DESCRIPTION,
    long_description_content_type="text/markdown",
    url="https://nezuko.trade",
    project_urls={
        'Documentation': 'https://docs.nezuko.trade',
        'Say Thanks!': 'https://nezuko.trade/discord',
        'Source': 'https://github.com/nezuko-ai/nezuko',
        'Tracker': 'https://github.com/nezuko-ai/nezuko/issues',
    },
    install_requires=REQUIRED_PACKAGES,
    entry_points='''
        [console_scripts]
        nezuko=nezuko.__init__:cli
    ''',
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires='>=3.10',
    include_package_data=True,
    package_data={
        '': ['*.dll', '*.dylib', '*.so', '*.json'],
    },
)
