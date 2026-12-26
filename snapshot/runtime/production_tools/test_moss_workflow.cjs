// Offline structural & profile isolation test for MOSS_模块化生产_v1.json (MOSS-First, zero Workbench).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const runtime = path.resolve(__dirname, '..');
const templatePath = path.join(__dirname, 'templates/MOSS_模块化生产_v1.json');
const workflowPath = path.join(runtime, 'ComfyUI/user/default/workflows/MOSS_模块化生产_v1.json');
const profilesPath = path.join(__dirname, 'profiles.json');

// 1. Byte-for-byte parity between template and runtime workflow
const templateBytes = fs.readFileSync(templatePath);
const workflowBytes = fs.readFileSync(workflowPath);
assert.deepEqual(templateBytes, workflowBytes, 'MOSS_模块化生产_v1.json template and workflow must match byte-for-byte');

const moss = JSON.parse(workflowBytes.toString('utf8'));
assert.equal(moss.id, 'cbddfa75-e393-59a6-be3b-5a769d84781d');
assert.equal(moss.nodes.length, 18, 'Expected 18 root nodes in MOSS_模块化生产_v1.json');
assert.equal(moss.links.length, 24, 'Expected 24 root links in MOSS_模块化生产_v1.json');
assert.equal(moss.groups.length, 8, 'Expected 8 groups in MOSS_模块化生产_v1.json');
assert.equal(moss.definitions?.subgraphs?.length, 6, 'Expected 6 native subgraphs');
assert.equal('uap_workbench' in (moss.extra || {}), false, 'Must have zero uap_workbench metadata');
assert.equal('uap_model_contracts' in (moss.extra || {}), false, 'Must have zero uap_model_contracts metadata');

// 2. Root link closure
const byId = id => moss.nodes.find(n => n.id === id);
for (const link of moss.links) {
    const [linkId, srcId, srcSlot, dstId, dstSlot] = link;
    const src = byId(srcId);
    const dst = byId(dstId);
    assert.ok(src, `Missing source node #${srcId}`);
    assert.ok(dst, `Missing target node #${dstId}`);
    assert.ok(src.outputs[srcSlot]?.links?.includes(linkId), `Source #${srcId}[${srcSlot}] missing link ${linkId}`);
    assert.equal(dst.inputs[dstSlot]?.link, linkId, `Target #${dstId}[${dstSlot}] missing link ${linkId}`);
}

// 3. Physical CLIP isolation on Lora Loader (LoraManager) #31
const loraNode = byId(31);
assert.equal(loraNode.type, 'Lora Loader (LoraManager)');
assert.equal(loraNode.inputs.find(i => i.name === 'clip'), undefined, '#31 Lora Loader must not wire clip input');
assert.deepEqual(loraNode.outputs.find(o => o.name === 'CLIP').links, [], '#31 Lora Loader CLIP output must stay empty');
assert.deepEqual(loraNode.outputs.find(o => o.name === 'trigger_words').links, [19], '#31 trigger_words must feed MOSS core');

// 4. All 6 subgraphs internal link closure & expected core settings
const sgByName = prefix => moss.definitions.subgraphs.find(sg => sg.name.startsWith(prefix));
for (const sg of moss.definitions.subgraphs) {
    const sgNode = id => sg.nodes.find(n => n.id === id);
    for (const link of sg.links) {
        if (link.origin_id === -10) {
            assert.ok(sg.inputs[link.origin_slot]?.linkIds?.includes(link.id), `SG ${sg.name} input ${link.origin_slot} missing ${link.id}`);
        } else {
            const orig = sgNode(link.origin_id);
            assert.ok(orig?.outputs[link.origin_slot]?.links?.includes(link.id), `SG ${sg.name} node #${link.origin_id} missing ${link.id}`);
        }
        if (link.target_id === -20) {
            assert.ok(sg.outputs[link.target_slot]?.linkIds?.includes(link.id), `SG ${sg.name} output ${link.target_slot} missing ${link.id}`);
        } else {
            const tgt = sgNode(link.target_id);
            assert.equal(tgt?.inputs[link.target_slot]?.link, link.id, `SG ${sg.name} node #${link.target_id} missing ${link.id}`);
        }
    }
}

const core = sgByName('MOSS 采样与解码');
assert.ok(core, 'Missing core MOSS subgraph');
const clipLoader = core.nodes.find(n => n.type === 'CLIPLoader');
const vaeLoader = core.nodes.find(n => n.type === 'VAELoader');
const ksampler = core.nodes.find(n => n.type === 'KSampler');
assert.equal(clipLoader.widgets_values[1], 'moss_image', 'CLIPLoader must use moss_image type');
assert.match(vaeLoader.widgets_values[0], /Flux2 VAE/i, 'VAELoader must use Flux2 VAE');
assert.equal(ksampler.widgets_values[2], 40, 'KSampler default steps must be 40');
assert.equal(ksampler.widgets_values[3], 3.0, 'KSampler default cfg must be 3.0');
assert.equal(ksampler.widgets_values[4], 'euler', 'KSampler default sampler must be euler');
assert.equal(ksampler.widgets_values[5], 'simple', 'KSampler default scheduler must be simple');
assert.ok(core.nodes.some(n => n.type === 'MOSSInjectTriggerWords'), 'Core subgraph must include MOSSInjectTriggerWords');
assert.ok(core.nodes.some(n => n.type === 'VRAMCleanup'), 'Core subgraph must include VRAMCleanup');

// 5. Output isolation check
const saveNode = byId(33);
assert.equal(saveNode.type, 'SaveImage');
assert.equal(saveNode.widgets_values[0], 'MOSS_Production/moss');

// 6. Profiles JSON isolation checks (4 MOSS-First profiles, zero Workbench coexistence, zero heavy legacy plugins)
const profiles = JSON.parse(fs.readFileSync(profilesPath, 'utf8'));
assert.deepEqual(Object.keys(profiles).sort(), ['diagnostic', 'maintenance', 'moss-minimal', 'production']);
assert.equal(profiles.production.length, 12);
assert.deepEqual(profiles['moss-minimal'], ['comfyui-lora-manager', 'comfyui_memory_cleanup']);
assert.deepEqual(profiles.maintenance, ['ComfyUI-Manager']);
assert.equal(profiles.diagnostic.includes('ComfyUI-Stocking-Texture'), false);
assert.equal(profiles.diagnostic.includes('comfyui-dev-utils'), true);

const forbiddenHeavy = [
    'ComfyUI-Unified-Prompt-Workbench',
    'comfyui-easy-use',
    'ComfyUI-Impact-Pack',
    'comfyui_controlnet_aux',
    'vnccs-utils',
    'ComfyUI-Olm-JoyCaption',
    'ComfyUI_UltimateSDUpscale',
    'ComfyUI-Olm-DragCrop',
    'ComfyUI-OpenPose-Studio',
    'ComfyUI-DazzleSwitch',
    'ComfyUI-GGUF',
    'comfyui-kjnodes',
];
for (const [name, plugins] of Object.entries(profiles)) {
    const hasWorkbench = plugins.includes('ComfyUI-Unified-Prompt-Workbench');
    const hasLoraMgr = plugins.includes('comfyui-lora-manager');
    assert.equal(hasWorkbench && hasLoraMgr, false, `${name}: Workbench must not coexist with comfyui-lora-manager`);
    for (const bad of forbiddenHeavy) {
        assert.equal(plugins.includes(bad), false, `${name}: forbidden legacy/heavy plugin ${bad} must be excluded`);
    }
}

console.log('PASS: MOSS_模块化生产_v1.json parity, root/subgraph link closure, physical CLIP isolation, and 4-profile MOSS-First isolation.');
