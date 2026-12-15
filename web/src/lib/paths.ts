import { base } from '$app/paths';

/** Prefixes an absolute site path. The mod serves from the root; the demo lives under a subfolder. */
export function withBase(path: string): string {
	return `${base}${path}`;
}

/** The demo has no server: scripts/demo.py stores each API response as a file with this same naming. */
export function apiUrl(path: string): string {
	return withBase(import.meta.env.VITE_DEMO ? `${path.replaceAll('%3A', '_')}.json` : path);
}

export function withoutBase(pathname: string): string {
	return pathname.slice(base.length) || '/';
}
