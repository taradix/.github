# Hosts

The taradix projects run on three hosts, each with Docker Engine and the
compose plugin. Every project is a compose project in `/srv/<project>`, set
up with the [new server runbook](runbooks/new-server.md).

| Host    | Hardware | Operating system | Projects |
| ------- | -------- | ---------------- | -------- |
| bender  | [System76 Meerkat](https://system76.com/desktops/meerkat/): Core i3-1315U (6 cores, 8 threads), 16 GB, 1 TB NVMe | Debian 12 | taralists, taramail, taramdj, tarameteo, taramid, taramux, taraprobe, tarapulse, tararchive, taraweb, tarawiki |
| nibbler | [NVIDIA Jetson Orin Nano Developer Kit Super](https://developer.nvidia.com/embedded/learn/get-started-jetson-orin-nano-devkit): Arm Cortex-A78AE (6 cores), 8 GB, 1 TB NVMe | Ubuntu 22.04, from JetPack | tarachat, taraprobe, tararchive |
| morbo   | [Hetzner CX23](https://www.hetzner.com/cloud/) virtual server: 2 AMD EPYC vCPUs, 4 GB, 40 GB | Debian 13 | taramux, taramx, taraprobe, tararchive |

bender and nibbler are at home, behind the router described in the
[new router runbook](runbooks/new-router.md). morbo is in Hetzner's cloud.

nibbler is an arm64 host, so its images must be built for `linux/arm64`.

## Why Docker

- **Deployment:** a project like taramail needs many services (Postfix,
  Dovecot, Rspamd, ClamAV, MySQL and more). Compose bundles them into one
  project that deploys the same way on every host.
- **Isolation:** each service runs in its own container, so one failing
  doesn't stop the others, and their dependencies don't conflict.
- **Security:** containers have limited privileges, can't reach the host
  directly, and talk over internal Docker networks.
