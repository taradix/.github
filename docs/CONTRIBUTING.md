# How to contribute

Thank you for thinking of contributing! This guide applies to every taradix
project. Replace `<project>` with the repository's name, like `taramail`.

## Reporting issues

Include the following information in your issue:

- What you expected to happen.
- What actually happened, with the full traceback if there was an error.
- If possible, a [minimal reproducible example](https://stackoverflow.com/help/minimal-reproducible-example).
- The versions you use, and whether the issue still happens on the latest
  code in `main`.

## Submitting patches

If there is no open issue for what you want to submit, open one for
discussion before working on a pull request.

Include the following in your patch:

- Tests if your patch adds or changes code. Make sure they fail without your
  patch.
- Updates to the relevant docs and docstrings.
- In a project with a `CHANGES.rst`, an entry in the same style as the other
  entries.

Code follows the [style guide](style_guide.md). Python code is linted with
[Ruff](https://docs.astral.sh/ruff/), which `make check` runs. Go code is
formatted with `gofmt` and checked with `go vet`.

## Setup

Install [Git](https://git-scm.com/downloads) and `make`, and what the
project's files call for:

- [uv](https://docs.astral.sh/uv/getting-started/installation/) for a
  `.python-version`, which uv installs.
- [Docker](https://docs.docker.com/engine/install/) with Compose for a
  `compose.yml`.
- [Node.js](https://nodejs.org/en/download) for a `.nvmrc`, in the version
  it names.
- [Go](https://go.dev/doc/install) for a `go.mod`, in the version it names.

Clone the repository and install the environment:

```text
git clone https://github.com/taradix/<project>.git
cd <project>
make setup
```

A Go project needs no `make setup`.

## Development

Create a branch, commit as you go, and open a pull request that links the
issue it fixes with `fixes #123`:

```text
git switch -c <branch> origin/main
git push -u origin <branch>
```

Run the tests and the checks before pushing:

```text
make test
make check
```

In a Go project, the tests need `git`:

```text
go test ./...
go vet ./...
gofmt -l .
```

The integration tests start the services with Docker Compose. A project
without tests of its own, like taracert, is tried in a project that
includes it, with that project's submodule on your branch.

## Testing the published images

In a project with a `backend`, its tests build the images from source. With
`IMAGE_TAG` set, as in CI, they test the prebuilt
`ghcr.io/taradix/<project>-*` images with that tag instead, as they will be
published. Local builds are tagged `dev`, so this tests the images of the
last build:

```text
IMAGE_TAG=dev make -C backend test
```

## Upgrading the database

In a project with `backend/alembic`, generate an upgrade script under
`backend/alembic/versions` with the `api` service:

```text
docker compose run -u $(id -u):$(id -g) -v $(pwd)/backend/alembic:/app/alembic --build api \
  bash -c "alembic upgrade head && alembic revision --autogenerate -m '<message>'"
```

Read more about [Alembic](https://alembic.sqlalchemy.org/en/latest/).

## Building the docs

In a project with `docs` or `backend/docs`, build them with
[Sphinx](https://www.sphinx-doc.org/en/master/), adding `-C backend` for
`backend/docs`:

```text
make docs
```

Open `build/html/index.html` in your browser. When adding a module, update
the API docs, from `backend` when that's where they are:

```text
uv run sphinx-apidoc --force --implicit-namespaces -o docs <package>
```

## Building the Android app

In a project with `android`, the app builds with Gradle, and takes the Maps
key as a property:

```text
cd android
./gradlew assembleDebug -PmapsApiKey=<key>
```

Without it the map stays blank. Put `mapsApiKey=<key>` in
`~/.gradle/gradle.properties` to stop passing it.
`make -C android test check` runs the unit tests and lint.

Push alerts need a Firebase project, which can be the Google project the
Maps key already belongs to. Its `android/google-services.json` is
committed: the file ships inside every APK, so it is not a secret. A build
without it warns and has no alerts. The backend sends through the same
project: set `FCM_CREDENTIALS` to the base64 of a service-account JSON, as
`.env.example` describes.
