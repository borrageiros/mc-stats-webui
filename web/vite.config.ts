import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';
import { serverIcon } from './server-icon-plugin.js';

declare const process: { env: Record<string, string | undefined> };

// Set by scripts/demo.py to build the public demo instead of the site bundled in the mod
const demo = Boolean(process.env.VITE_DEMO);
const outDir = demo ? 'build-demo' : 'build';

export default defineConfig({
	server: {
		port: 5173,
		proxy: {
			'/api': 'http://127.0.0.1:25580',
			'/mojang/session': {
				target: 'https://sessionserver.mojang.com',
				changeOrigin: true,
				secure: true,
				rewrite: (path) => path.replace(/^\/mojang/, '')
			},
			'/mojang/textures': {
				target: 'https://textures.minecraft.net',
				changeOrigin: true,
				secure: true,
				rewrite: (path) => path.replace(/^\/mojang\/textures/, '')
			}
		}
	},
	preview: {
		port: 4173
	},
	plugins: [
		serverIcon(),
		sveltekit({
			compilerOptions: {
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			paths: {
				relative: false,
				base: (process.env.BASE_PATH ?? '') as '' | `/${string}`
			},
			adapter: adapter({
				pages: outDir,
				assets: outDir,
				// GitHub Pages serves 404.html for unknown paths, which lets the client router take over
				fallback: demo ? '404.html' : '200.html',
				precompress: false,
				strict: true
			})
		})
	]
});
