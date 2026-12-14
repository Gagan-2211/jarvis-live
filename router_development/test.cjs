const assert = require('node:assert/strict');
const { routeRequest } = require('./build/routing-policy.js');
const now=1000000;
const base={mode:'AUTO',now,usage:{sessionRemaining:90,weeklyRemaining:98,checkedAt:now},localAvailable:true,nativeAvailable:true,localIsolationVerified:true};
let count=0;
function test(text,route,extra={}) {assert.equal(routeRequest({...base,text,...extra}).route,route,text);count++;}
test('Good morning, JARVIS','local');
// Typical wake-word prefix is handled.
test('JARVIS, good morning!','local');test('Hello','local');test('What is the German word for apple?','local');test('What time is it?','native');test('125*48','native');test('Find robotics internships in Germany','cloud');test('Explain ROS 2 navigation','cloud');test('hello','cloud',{contextDependent:true});
test('Hello','cloud',{hasAttachment:true});
test('Hello','blocked',{mode:'LOCAL',localAvailable:false});
test('Hello','blocked',{mode:'LOCAL',localIsolationVerified:false});
test('What is the news?','blocked',{mode:'LOCAL'});
test('Find internships','approval',{usage:undefined});
test('Find internships','approval',{usage:{sessionRemaining:99,weeklyRemaining:9,checkedAt:now}});
test('Find internships','blocked',{cloudApproved:true,usage:{sessionRemaining:0,weeklyRemaining:99,checkedAt:now}});
test('Find internships','cloud',{cloudApproved:true,usage:undefined});
test('hello','cloud',{mode:'SMART'});
test('hello','cloud',{localIsolationVerified:false});
test('','blocked');
assert.equal(routeRequest({...base,text:'complex problem',mode:'DEEP THINK'}).reasoning,'high');count++;
console.log(`${count} routing policy tests passed`);
