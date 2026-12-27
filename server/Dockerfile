# Runtime for the native Linux DayZ server. The game and mods are NOT in the
# image: manage.py downloads them to the data disk (DECISIONS.md, D3).
FROM ubuntu:24.04

# lib32*: SteamCMD is a 32-bit program. libcap2: loaded by DayZServer.
# tzdata: without it, the TZ setting in compose.yaml is silently ignored.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates curl lib32gcc-s1 lib32stdc++6 libcap2 python3 tzdata \
    && rm -rf /var/lib/apt/lists/*

# The uid must match dayz_uid in terraform/files/host-setup.sh.
RUN useradd --uid 1500 --create-home dayz \
    && mkdir -p /opt/steamcmd /data /config \
    && curl -fsSL https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz \
        | tar -xz -C /opt/steamcmd \
    && chown -R dayz:dayz /opt/steamcmd /data

COPY manage.py /usr/local/bin/manage.py

USER dayz
WORKDIR /data
ENTRYPOINT ["python3", "/usr/local/bin/manage.py"]
CMD ["run"]
