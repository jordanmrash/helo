# Front door

The front door is an optional, small reverse proxy that sits in front of one local MCP bridge. It is a reference design, not a hosted service.

## Design

- **Loopback only.** Both the bridge and the front door listen on the loopback interface. Neither binds to an external interface. The front door listens on `127.0.0.1` (IPv4) only.
- **Secret path.** A request is forwarded only when its path is exactly `/mcp/<secret>`. Any other path, or any method other than `GET`, `POST` or `DELETE`, receives a bare `404`. A query string on the secret path is accepted and is not forwarded.
- **Secret handling.** The secret is read at startup from a local file with restricted permissions. It must be at least 40 URL-safe characters, is compared in constant time, and is never written to logs. Rotate it by replacing the file and restarting the process; a running process keeps using the secret it started with.
- **Bounded input.** A request body of up to 1 MiB (1,048,576 bytes) is forwarded. One byte more is answered with `413`, is never forwarded, and the connection is closed. The rest of the upload is discarded rather than buffered, and a client that keeps sending past 2 MiB is disconnected, so a very large upload may see the connection close instead of the `413`. Upstream failures return `502`.
- **Transparent headers (v3).** All request and response headers except hop-by-hop headers are forwarded, because newer MCP clients validate request headers against the body.
- **Bridge unchanged.** The bridge keeps its own local `/mcp` path; the front door rewrites the forwarded request to it.

## Tests

[`frontdoor/tests/frontdoor.test.mjs`](../frontdoor/tests/frontdoor.test.mjs) starts the real front door as a child process in front of a stub upstream and checks, over loopback with random ports and a random secret:

- **Routing.** The exact secret path is forwarded to the upstream `/mcp` path with its body intact. `GET` and `DELETE` are forwarded. Every other method, and twelve kinds of wrong path (a trailing slash, a truncated secret, a same-length wrong secret, a percent-encoded secret and others), get a bare `404` and never reach the upstream.
- **Forwarding.** Request headers pass through except hop-by-hop ones. The upstream's status, headers and body come back unchanged, including a 300 KB response, byte for byte.
- **The log.** A success is logged without any request or response body. An upstream `4xx` or `5xx` is returned to the client in full but logged cut to 400 characters.
- **Failure.** `502` when the upstream is not listening, and the front door keeps serving afterwards.
- **Size.** Exactly 1 MiB is forwarded. One byte more gets a `413` on each of 25 attempts over a reused connection. 1.5 MiB and a body without a content-length are refused the same way. A much larger upload is never forwarded.
- **Loopback only.** Connections to `127.0.0.1` succeed and connections to the machine's non-loopback address are refused. A control server bound to every interface proves that address is reachable, so a refusal means something.
- **Start-up and the secret.** The four arguments are required, a secret under 40 characters or with characters outside A-Z, a-z, 0-9, underscore and hyphen is refused without being echoed, surrounding whitespace in the file is ignored, and the secret appears in neither the log nor the console output. Replacing the secret file takes effect only after a restart.

Run them with Node 22 or newer. They need no packages:

```sh
node --test --test-reporter=spec frontdoor/tests/frontdoor.test.mjs
```

CI runs them on Node 22 and 24, on Ubuntu and on Windows. CI fails, instead of skipping, if the runner has no non-loopback address, so the loopback check cannot be skipped silently.

The size tests use a reused (keep-alive) connection on purpose. Before this was tested, the front door destroyed the connection right after queuing its `413`, and a client that was still sending its body lost the response about half the time (measured on Linux with Node 24); with a fresh connection per request the loss did not show. The front door now keeps reading and discarding the upload, up to 2 MiB, so the `413` is delivered.

## What the tests do not cover

- **The constant-time comparison.** Timing cannot be tested reliably. The tests check the result of the comparison, not how long it takes.
- **The upstream timeout** (330 seconds).
- **TLS.** The front door speaks plain HTTP. Whatever exposes it must provide TLS.
- **Rate limiting and slow clients.** There is none.
- **IPv6, HTTP/2 and `Upgrade` requests.**
- **File permissions** of the secret file and of the log file.
- **How the front door is exposed**, for example through a tunnel.

## Remote reachability

If remote access is needed, the operator supplies it with a port-forwarding tunnel that points at the front door, never directly at the bridge. That configuration is specific to each machine and is deliberately not part of this repository.

## Known limitation

When the upstream answers with a `4xx` or `5xx`, the log keeps the header names, the protocol version and the first 400 characters of the request and response bodies to help diagnosis. Those bodies can include tool arguments. Treat front-door log files as sensitive and keep them out of version control.

## Usage

```sh
node frontdoor/frontdoor.mjs <listenPort> <upstreamPort> <secretFile> <logFile>
```
