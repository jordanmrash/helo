# Front door

The front door is an optional, small reverse proxy that sits in front of one local MCP bridge. It is a reference design, not a hosted service.

## Design

- **Loopback only.** Both the bridge and the front door listen on the loopback interface. Neither binds to an external interface.
- **Secret path.** A request is forwarded only when its path is exactly `/mcp/<secret>`. Any other path, or any method other than `GET`, `POST` or `DELETE`, receives a bare `404`.
- **Secret handling.** The secret is read at startup from a local file with restricted permissions. It must be at least 40 URL-safe characters, is compared in constant time, and is never written to logs. Rotate it by replacing the file and restarting the process.
- **Bounded input.** Request bodies over 1 MB are refused with `413`. Upstream failures return `502`.
- **Transparent headers (v3).** All request and response headers except hop-by-hop headers are forwarded, because newer MCP clients validate request headers against the body.
- **Bridge unchanged.** The bridge keeps its own local `/mcp` path; the front door rewrites the forwarded request to it.

## Remote reachability

If remote access is needed, the operator supplies it with a port-forwarding tunnel that points at the front door, never directly at the bridge. That configuration is specific to each machine and is deliberately not part of this repository.

## Known limitation

When the upstream answers with a `4xx` or `5xx`, the log keeps the header names, the protocol version and the first 400 characters of the request and response bodies to help diagnosis. Those bodies can include tool arguments. Treat front-door log files as sensitive and keep them out of version control.

## Usage

```sh
node frontdoor/frontdoor.mjs <listenPort> <upstreamPort> <secretFile> <logFile>
```
