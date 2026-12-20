#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const script = fileURLToPath(new URL('./compass_cli.py', import.meta.url));
const result = spawnSync('python3', ['-IBS', script, ...process.argv.slice(2)], { stdio: 'inherit' });
if (result.error) console.error('Repo Compass needs Python 3.11+ on PATH:', result.error.message);
process.exitCode = result.status ?? 1;
