import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=path=>readFileSync(new URL('../../'+path,import.meta.url),'utf8');
const {archiveLink}=await import('data:text/javascript;base64,'+Buffer.from(read('booktest/vendor-view.js')).toString('base64'));

test('archive link uses actual recovery directory and site slug rules',()=>{
 const links=Array.from(read('_includes/old_site_links.html').matchAll(/href="([^"]+)"/g),m=>m[1]);
 assert.equal(archiveLink('Bighorn Burnings',links),'https://blog.edgeofliberty.us/bighorn-burnings');
 assert.equal(archiveLink('Café & Crafts',['https://blog.edgeofliberty.us/cafe-crafts/']),'https://blog.edgeofliberty.us/cafe-crafts/');
 assert.equal(archiveLink('No matching entry',links),null);
});
test('reject unrelated origins, partial slugs and empty identifiers',()=>{
 assert.equal(archiveLink('Shop',['https://blog.edgeofliberty.us/shop-2','https://example.org/shop']),null);
 assert.equal(archiveLink('&',['https://blog.edgeofliberty.us/']),null);
});
test('no participation question or alternate identity prompt',()=>{
 assert.doesNotMatch(read('booktest/index.html'),/vendor-identifier|previous-proof|id="participation"/);
});
