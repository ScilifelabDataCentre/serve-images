# Serve RStudio image

Uses Rocky Linux 10, Posit's published R 4.6.2 binary and the official RStudio Server 2026.11.1 release. The base image digest and both RPM SHA256 hashes are pinned in `Dockerfile`; RStudio's hash is checked against its published release checksum. R and RStudio are installed from released binaries, with no custom tool builds or security patches.

## R package installation

The image retains the standard C, C++ and Fortran compilers, `make`, glibc development files, kernel userspace headers, and the development libraries previously provided for R packages. R itself supplies its development headers under `/opt/R/4.6.2`. The Rocky, CRB and EPEL repositories supply system dependencies.

The default CRAN repository is Posit's RHEL 10 binary repository, with the R-version user agent configured. Users can install released binaries or compile CRAN/Bioconductor packages from source. A writable default personal library is created for the non-root user, so ordinary `install.packages()` calls work without a custom library path. Tidyverse, BiocManager/BiocVersion 3.23 and document rendering remain available. `pandoc` uses the official binary bundled with RStudio's Quarto.

Moving from Ubuntu to Rocky changes system library versions and package-manager commands. Existing user libraries compiled on Ubuntu may need reinstalling; compatibility tests cover new binary and source installs. Check existing projects and persistent user libraries before deployment.

## Serve integration

Runs as `jovyan`, UID/GID **1000:1000**, matching `serve-charts/apps/rstudio`. The workspace is `/home/jovyan`, on port 8787. Advisory file locks and `www-frame-origin=same` are retained. `DISABLE_AUTH=1` uses Serve's gateway authentication; no default password is embedded or changed at startup.

The image targets `linux/amd64`. Rocky 10 has a newer CPU baseline than Ubuntu 24.04; verify target hardware before using it outside the tested Serve setup. The current Serve worker nodes advertise AVX2/FMA3 and the local AMD64 runtime tests exercise the image. No deployment or persistent user data is changed by rebuilding it.

## Build and test

```sh
docker build --pull --platform linux/amd64 -t test-image ./serve-rstudio
python3 -m pip install -r ./serve-rstudio/tests/requirements.txt
IMAGE_NAME=test-image python3 -m pytest ./serve-rstudio/tests
```

Tests use localhost-only ports and disposable containers/volumes, with Serve's identity, dropped capabilities and no privilege escalation. They cover RStudio console execution, tidyverse modelling/plotting and fonts, mounted storage, R/Bioconductor configuration, native extension compilation, a mixed C/C++/Fortran R package, real CRAN binary/source installation, R Markdown and bundled Quarto rendering. The CRAN installation test needs internet access.

The base change replaces the Ubuntu header package responsible for the previous critical/high report with Rocky's maintained compiler/header packages. The development headers are retained, and package/vulnerability metadata is intact. No ignore-file or VEX exclusions are used. Ubuntu and Rocky use different advisory feeds; container image changes do not update the cluster's running kernel.

Update the base digest and official version/checksum pins when compatible releases are available, then rebuild, test and rescan. Keep Bioconductor pinned to a released cohort compatible with R.

Official sources:

- [Posit platform support](https://docs.posit.co/platform-support.html)
- [Posit R binary installation](https://docs.posit.co/resources/install-r.html)
- [RStudio Server RHEL installation](https://docs.posit.co/ide/server-pro/admin/getting_started/installation/install-rstudio-server.html)
- [RStudio RPM release checksum](https://dailies.rstudio.com/rstudio/montauk-daisy/server/rhel9-x86_64/2026-11-1-204/)
- [Posit binary package support](https://docs.posit.co/rspm/admin/serving-binaries.html)
