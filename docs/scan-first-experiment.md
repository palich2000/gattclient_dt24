# Opt-in scan-first experiment

This is an experiment, not a demonstrated fix or a production service update.
The default startup order is unchanged. `--scan-first` enables raw HCI scanning
before the DT24 connection, waits for the first valid advertisement from the
configured Ruuvi MAC (not just any nearby advertiser), and proceeds to DT24 on
that event or a 20-second monotonic deadline. Scanning is not disabled/re-enabled
between the wait and connection. A receive error or termination signal aborts
rather than connecting DT24. The timer is only the advertising wait; connection
establishment has its own existing behavior and needs an outer runtime bound.

The current DT24 connection function blocks. During that connection attempt,
HCI advertising events can queue until the normal event loop begins; this mode
does not introduce a concurrent reader thread or promise zero packet loss.

Adapter reset is deliberately external and opt-in. There is no reset on every
service restart. No scan parameters, power settings, MQTT cadence or production
configuration are changed by this experiment.

## Baseline, 2026-11-20 UTC

The retained journal available for the requested 24-hour query covered
13:36:19 through 18:44:22, not the whole day. It contained 309 Ruuvi health
summaries, 156 stale summaries, all under PID 2756. There were no DT24 connect,
disconnect or systemd restart events in that window. Every stale Ruuvi summary
had a fresh DT24 summary from the same PID within three seconds. Maximum observed
measurement age was 5829.5 seconds. This rules out reconnects as a prerequisite
for these observed gaps, not interference from an established GATT connection.

USB power/control was `on`, runtime_status `active`, runtime_suspended_time `0`.
This does not measure internal controller scan state. Journal evidence is saved
on zigbeegate at `/home/palich/hermes/ble-mqtt-deploy/correlation-20261120.json`.

## Prepared trial

Run the reviewed wrapper as palich, without a sudo prefix:

```sh
bash /home/palich/hermes/ble-mqtt-deploy/try-scan-first.sh
```

It requests sudo for fixed system operations, installs a pinned artifact into a
separate root-owned executable path and checks the copied hash before execution.
It refuses an existing test unit or unexpected adapter address. An existing
test executable is reused only if its hash matches and it is a regular,
non-symlink, root:root-owned file with mode 0755.
The production binary/config are not replaced. The wrapper stops production,
waits up to ten seconds for hci0 connections to clear, refuses reset if they
remain (printing the connection list), resets hci0, then starts the test
as palich with CAP_NET_RAW in a transient systemd unit. The test has MQTT disabled
and runs for 600 seconds after connection, bounded by a 660-second unit lifetime.
Normal shell exit/interrupt stops the test and attempts to restart production.
SIGKILL, loss of the shell/host, sudo failure or a reboot cannot guarantee cleanup.

During the test DT24/Ruuvi production MQTT telemetry is unavailable. HA live YAML
was checked separately: load shedding uses tele/main-power/LWT, not this reader's
tele/hass-batt/LWT. This observation is scoped to the inspected configuration.

Watch the test from another terminal:

```sh
journalctl -u ble-mqtt-scan-first-test.service -f
```

The wrapper saves `scan-first-live.log` in the deployment directory. On return,
check production ActiveState, actual fresh MQTT data and Ruuvi sequence progression.
If interrupted externally, explicitly inspect both units before any manual restart;
do not run two readers together. The separate protected test executable remains
for evidence; retries verify and reuse it rather than blindly overwriting.
The journal start timestamp uses the host-local space-separated format accepted
by the installed older journalctl. Sandbox wrapper tests cover delayed release,
persistent-connection refusal/restoration, safe retries and log capture.

## Validation and status

Local full standalone and combined integration tests passed. Native ARM
combined-test and config-only validation passed. Socketpair tests exercise the
actual raw parser: wrong MAC is ignored, timeout proceeds, cancellation aborts,
valid first target packet is accepted without stopping scanning. CLI validation
requires combined mode. The operator ran the bounded hardware trial below;
the SSH account still lacks passwordless sudo.

## Hardware result, 2026-11-20 UTC

The first wrapper attempt refused reset because an ACL connection remained after
service stop; production was restored. The corrected wrapper was then run by the
operator. Scan-first began at 19:20:01, reached its 20-second deadline without a
valid target report, and connected DT24 at 19:20:23. At 19:30:23 it completed with
638 DT24 frames and zero valid Ruuvi reports/measurement changes.

Cleanup logged `Ruuvi scan disable failed: Input/output error`. The unit nevertheless
reported success; this is a cleanup-status limitation, not proof that the adapter
was left scanning or proof of why Ruuvi reception failed.

The normal service restarted at 19:30:23 (PID 8466, zero restarts at inspection).
Ruuvi fresh-data transition appeared at 19:30:26. A subsequent 35-second read-only
MQTT observation received three distinct DT24 timestamps and four Ruuvi messages
containing two distinct measurement sequences. Both broker LWTs and Ruuvi sensor
availability were Online; last observed measurement age was 20.331 seconds.

This single run did not demonstrate benefit from reset plus scan-first. It also
does not prove startup order caused the absence: changing radio conditions and
other controller interactions were not isolated. Keep the normal production
startup order; do not promote this experimental mode as a fix. Investigate the
actual HCI command completion/status around connection and cleanup before another
controller-policy change. Test log: the deployment directory's scan-first-live.log.
