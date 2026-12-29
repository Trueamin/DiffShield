# Security & Engineering Validation Scope

**DiffShield** is an **offline transformer and busbar differential protection (`ANSI 87T/87B/87Q/64REF/24`) toolkit** crafted by **Trueamin**.

- **100% Offline:** Zero SCADA connections, zero live relay writes, and zero external network requests.
- **Hardened Web Bench:** Binds strictly to `127.0.0.1:8108` with `Content-Security-Policy` (`default-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `128 KB` JSON body cap, and canonical static path confinement.
- **Engineering Note:** Cross-verify differential slope, harmonic-blocking, and vector-group settings in certified relay configuration software before applying to energized power transformers or busbars.
