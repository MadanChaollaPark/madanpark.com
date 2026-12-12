import config from '../cloudflare.config.ts';
import {cleanBuildOutputDir,writeAssets,writeRootConfig,writeWorkerConfig,readBuildOutput} from '@cloudflare/build-output-utils';
import {execFileSync} from 'node:child_process';
import {mkdtemp, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const root = process.cwd();
const staging = await mkdtemp(join(tmpdir(), 'madanpark-'));
try {
  execFileSync('python3', ['scripts/localize.py', '--output', staging], {stdio: 'inherit'});
  await cleanBuildOutputDir(root);
  await writeAssets({root, sourceDirectory: staging});
  await writeWorkerConfig({root, config: config.worker});
  await writeRootConfig({root, settings: config.settings, buildContext: { isPreview: false }});
  const output = await readBuildOutput(root);
  console.log(`Built ${output.workers.default.config.name}: static assets only.`);
} finally {
  await rm(staging, {recursive: true, force: true});
}
