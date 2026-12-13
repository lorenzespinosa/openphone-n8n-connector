import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const file = new URL('../workflows/sms-auto-responder.json', import.meta.url);
const workflow = JSON.parse(readFileSync(file, 'utf8'));
const checks = workflow.nodes.filter(node => node.name === 'Check STOP Keywords & Hours');
if (workflow.active !== false || checks.length !== 1 || checks[0].type !== 'n8n-nodes-base.code') {
  throw new Error('Expected one keyword check in the inactive SMS workflow.');
}

// Run only the reviewed text rule, never the rest of the node or workflow.
const code = checks[0].parameters.jsCode;
const rule = code.slice(code.indexOf('const optOutKeywords ='), code.indexOf('// Check business hours')).trim();
const reviewed = '0936bc60095520c4108c3a31852c5af5cf7c7d1a2cb0768d88257784afb2b5f2';
if (createHash('sha256').update(rule).digest('hex') !== reviewed) {
  throw new Error('Opt-out rule changed. Review it before updating the preview checksum.');
}

console.log('Offline preview: no SMS sent.');
for (const messageBody of ['STOP', 'END', 'Please take me off your sending list.', 'Are you open this weekend?']) {
  const stop = runInNewContext(`${rule}\nisOptOut`, { messageBody }, { timeout: 100 });
  const decision = stop ? 'Opt-out: do not reply.' : 'No match: not permission to reply.';
  console.log(`"${messageBody}" -> ${decision}`);
}
