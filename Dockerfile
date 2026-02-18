ARG TEST_BUILD=0
FROM python:3.11-slim-bullseye AS nezuko_basic_env
ENV PYTHONUNBUFFERED 1

RUN apt-get update \
    && apt-get -y install git build-essential libssl-dev \
    && apt-get clean \
    && pip install --upgrade pip

RUN pip3 install Cython numpy

# Prepare environment
RUN mkdir /nezuko-docker
WORKDIR /nezuko-docker

# Install dependencies
COPY requirements.txt /nezuko-docker
RUN pip3 install -r requirements.txt

# Build
COPY . /nezuko-docker
RUN pip3 install -e .

FROM nezuko_basic_env AS nezuko_with_test_0
WORKDIR /home

FROM nezuko_basic_env AS nezuko_with_test_1
RUN pip3 install codecov pytest-cov
ENTRYPOINT pytest --cov=./ # && codecov

FROM nezuko_with_test_${TEST_BUILD} AS nezuko_final
