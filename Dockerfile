# The journey runner: the prior-auth checker and the EOB Explainer, each in its own
# virtual environment at a pinned commit, plus the journey script that drives them.
FROM python:3.13-slim

ARG PA_REF
ARG EOB_REF
# Source archives straight from GitHub at the pinned commits (no git needed in the image).
RUN set -eux; \
    for app in "pa pa-requirements-checker ${PA_REF}" "eob eob-explainer ${EOB_REF}"; do \
      set -- $app; \
      mkdir -p /apps/$1 && cd /apps/$1; \
      python -c "import sys, tarfile, urllib.request as u; \
tarfile.open(fileobj=u.urlopen(sys.argv[1]), mode='r|gz').extractall('.', filter='data')" \
        "https://codeload.github.com/pushkarc20/$2/tar.gz/$3"; \
      mv "$2-$3"/* "$2-$3"/.[!.]* . 2>/dev/null || true; rmdir "$2-$3"; \
      python -m venv .venv; \
      .venv/bin/pip install --no-cache-dir -q -r requirements.lock.txt; \
      .venv/bin/pip install --no-cache-dir -q --no-deps -e .; \
    done

WORKDIR /app
COPY journey journey
ENTRYPOINT ["python", "-m", "journey.run"]
CMD ["--fhir", "http://hapi:8080/fhir", "--caresignal", "http://caresignal:8000", \
     "--pa-dir", "/apps/pa", "--eob-dir", "/apps/eob", "--out", "/out"]
