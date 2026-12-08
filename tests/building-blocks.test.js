import test from 'node:test';
import assert from 'node:assert/strict';
import {JSDOM} from 'jsdom';
const dom=new JSDOM('');globalThis.window=dom.window;globalThis.document=dom.window.document;
const {makeBlock,extraBlocks,insertWetFootnote}=await import('../building-blocks.ts');
const {cleanHtml}=await import('../converter.ts');
test('all text building blocks survive export cleanup with semantic elements',()=>{
 assert.equal(extraBlocks.length,10);
 for(const [key] of extraBlocks.filter(([key])=>!['figure','footnote'].includes(key))) assert.ok(cleanHtml(makeBlock(key,'','en')),key);
 assert.match(cleanHtml(makeBlock('quote','','en')),/<cite>/);
 assert.match(cleanHtml(makeBlock('contact','','en')),/<address>/);
 assert.match(cleanHtml(makeBlock('code','','en')),/&lt;p&gt;/);
});
test('footnote references stay unique and reciprocal across insertions',()=>{
 for(const language of ['en','fr']) {
  const source='<p id="fn1">Existing anchor</p><p>Text needing notes.</p>';
  const first=insertWetFootnote(source,source.lastIndexOf('</p>'),language);
  const second=insertWetFootnote(first.html,first.html.indexOf('</p>'),language);
  assert.equal(first.noteNumber,2);
  assert.equal(second.noteNumber,3);
  const doc=new JSDOM(cleanHtml(second.html)).window.document;
  const ids=[...doc.querySelectorAll('[id]')].map(e=>e.id);assert.equal(new Set(ids).size,ids.length);
  assert.equal(doc.querySelectorAll('aside.wb-fnote').length,1);
  assert.equal(doc.querySelectorAll('aside.wb-fnote dd').length,2);
  assert.equal(doc.querySelectorAll('a').length,4);
  for(const a of doc.querySelectorAll('a')) assert.ok(doc.getElementById(a.hash.slice(1)));
  assert.match(doc.querySelector('#fn3 .fn-rtn .wb-inv').textContent,language==='fr'?/^Retour à la référence de la note de bas de page /:/^Return to footnote /);
 }
});

