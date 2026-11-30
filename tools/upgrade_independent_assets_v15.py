#!/usr/bin/env python3
"""Astra 0.15: 1,024 independent, nonlinked sample source IDs.
Run from the root of an AstraStudio-Android checkout. Idempotent: applies exact
checked substitutions, regenerates Kotlin/C++ capacity constants, updates the
source checksum manifest, and leaves existing recordings/projects untouched.
"""
from pathlib import Path
import hashlib

root=Path(__file__).resolve().parents[1]
app='app/src/main/java/com/weskestis/astrastudio/'
cpp='app/src/main/cpp/'
changed=[]

def patch(path,*rules):
    f=root/path
    text=f.read_text()
    prev=text
    for old,new in rules:
        if new in text:
            # Idempotent when the new text is already in place.
            continue
        n=text.count(old)
        if not n:raise AssertionError(f'{path} missing patch anchor: {old[:100]}')
        text=text.replace(old,new)
    if text!=prev:
        f.write_text(text)
        changed.append(path)

patch('tools/capacity-schema.json',
    ('"projectJsonBytes": 33554432','"assets": 1024,\n  "projectJsonBytes": 67108864'))
patch('tools/generate_capacity_schema.py',
    ("assert 1<=s['tracks']<=64 and 1<=s['scenes']<=32",
     "assert 1<=s['tracks']<=64 and 1<=s['scenes']<=32\nassert 64<=s['assets']<=4096"),
    ("('JSON_BYTES','kProjectJsonBytes',s['projectJsonBytes']),",
     "('JSON_BYTES','kProjectJsonBytes',s['projectJsonBytes']),('ASSETS','kAssetCount',s['assets']),"))
patch(cpp+'project/Project.h',('kAssets=64,kMaxRegions','kAssets=kAssetCount,kMaxRegions'))
patch(cpp+'sampler/Sampler.h',
    ('#pragma once','#pragma once\n#include "core/Limits.h"'),
    ('std::array<std::shared_ptr<const project::Sample>,64>',
     'std::array<std::shared_ptr<const project::Sample>,kAssetCount>'))
patch(cpp+'sampler/Sampler.cpp',('z.asset<64&&sources','z.asset<kAssetCount&&sources'))
patch(cpp+'AudioEngine.h',('std::array<std::string,64> samplePaths','std::array<std::string,kAssetCount> samplePaths'))
patch(cpp+'native-lib.cpp',
    ('env->GetArrayLength(ids)>64','env->GetArrayLength(ids)>astra::project::kAssets'),
    ('std::array<std::string,64> oldPaths,nextPaths;std::array<jint,64> indices{}',
     'std::array<std::string,astra::project::kAssets> oldPaths,nextPaths;std::array<jint,astra::project::kAssets> indices{}'),
    ('id<0||id>=64','id<0||id>=astra::project::kAssets'))
patch(app+'project/ProjectModel.kt',
    ('assets.size>64||','assets.size>ProjectLimits.ASSETS||'),
    ('a.id !in 0..63','a.id !in 0 until ProjectLimits.ASSETS'),
    ('c.asset !in -1..63','c.asset !in -1 until ProjectLimits.ASSETS'))
patch(app+'project/SampleInstrument.kt',
    ('asset !in -1..63','asset !in -1 until ProjectLimits.ASSETS'))
patch(app+'project/ProjectCodec.kt',
    ('a.items(64).map{i->val x=a.getJSONObject(i);val w=x.getJSONArray("waveform")',
     'a.items(ProjectLimits.ASSETS).map{i->val x=a.getJSONObject(i);val w=x.getJSONArray("waveform")'))
patch(app+'project/ProjectFiles.kt',
    ('limit in 1..64','limit in 1..ProjectLimits.ASSETS'),
    ('(64 samples).','(${ProjectLimits.ASSETS} samples).'),
    ('seen.size<=65','seen.size<=ProjectLimits.ASSETS+1'))
patch(app+'project/AudioStorage.kt',('project.assets.size<64','project.assets.size<ProjectLimits.ASSETS'))
patch(app+'project/Resampling.kt',
    ('or 64 sample limits.','or ${ProjectLimits.ASSETS} sample limits.'),
    ('d.project.assets.size<64','d.project.assets.size<ProjectLimits.ASSETS'),
    ('64 samples.','${ProjectLimits.ASSETS} samples.'))
patch(app+'project/InstrumentLibrary.kt',
    ('(0..63).firstOrNull','(0 until ProjectLimits.ASSETS).firstOrNull'),
    ('maximum 64).','maximum ${ProjectLimits.ASSETS}).'),
    ('val existing=assets.firstOrNull{it.file.startsWith(prefix)||it.file.startsWith("pack_${expected.second}_")}',
     'val existing: AudioAsset? = null // Always copy the sound on instrument load; never link sample asset identities.'))

patch(app+'audio/AudioService.kt',
    ('val id=(0..63).firstOrNull','val id=(0 until ProjectLimits.ASSETS).firstOrNull'),
    ('up to 64 audio files.','up to ${ProjectLimits.ASSETS} audio files.'),
    ('items.size+d.project.assets.size<=64','items.size+d.project.assets.size<=ProjectLimits.ASSETS'),
    ('val ids=(0..63).filter','val ids=(0 until ProjectLimits.ASSETS).filter'),
    ('A project holds 64 samples.','A project holds ${ProjectLimits.ASSETS} samples.'),
    ('uris.size<=64-d.project.assets.size','uris.size<=ProjectLimits.ASSETS-d.project.assets.size'),
    ('Choose at most ${64-d.project.assets.size} samples.','Choose at most ${ProjectLimits.ASSETS-d.project.assets.size} samples.'),
    ('files.importPack(uris[0],64-d.project.assets.size,cancelled)','files.importPack(uris[0],ProjectLimits.ASSETS-d.project.assets.size,cancelled)'),
    ('d.project.assets.size<64','d.project.assets.size<ProjectLimits.ASSETS'),
    ('This project has 64 audio sources.','This project has ${ProjectLimits.ASSETS} audio sources.'),
    ('d.project.assets.size+16<=64','d.project.assets.size+16<=ProjectLimits.ASSETS'),
    ('val existing=d.project.assets.firstOrNull{it.file.startsWith(prefix)}',
     'val existing: AudioAsset? = null; // Each pack assignment gets an independently editable asset.'),
    ('val existing=FactorySamples.names.map{name->d.project.assets.firstOrNull{it.group=="Astra starter kit"&&it.name==name}}',
     'val existing: List<AudioAsset?> = List(FactorySamples.names.size){null} // Independent starter kit instance.'))

old_assign='''    fun assignSample(track: Int,pad: Int,asset: Int,layer: Int=0){if(track in 0 until ProjectLimits.TRACKS&&pad in -1..15)projectEdit{p->val a=p.asset(asset)?:error("Choose a sample.");p.instrument(track){i->i.editLayer(pad,layer){it.load(a)}.copy(mode=if(pad<0)1 else 2)}}}'''
new_assign='''    /** Each assignment receives its own editable asset and audio filename.
     * The source library sound remains unchanged. File I/O stays off the callback. */
    private fun independentAsset(d: ProjectDocument,source: AudioAsset): Pair<ProjectDocument,AudioAsset> {
        require(AudioStorage.canAdd(d.project,source.frames)){"Independent assignment exceeds the 1,024-slot or 8 GiB source budget."}
        val id=(0 until ProjectLimits.ASSETS).firstOrNull{n->d.project.asset(n)==null}?:error("Project asset pool is full.")
        val file=File(files.audioDir,"ind_${id}_${java.util.UUID.randomUUID().toString().replace("-","").take(12)}.wav")
        try {
            files.audioFile(source).inputStream().use{input->file.outputStream().use{ProjectFiles.copy(input,it,ProjectFiles.MAX_MEDIA_BYTES,cancelled)}}
            val copy=source.copy(id=id,file=file.name,name=(source.name+" #"+id).take(128))
            val next=d.copy(project=d.project.copy(assets=d.project.assets+copy))
            require(next.valid()){ "The independent sample exceeds the project capacity." }
            loadAssets(next)
            return next to copy
        }catch(e:Exception){file.delete();throw e}
    }
    fun assignSample(track: Int,pad: Int,asset: Int,layer: Int=0){
        if(track !in 0 until ProjectLimits.TRACKS||pad !in -1..15)return
        work("Assigning independent sound",{d->
            val source=d.project.asset(asset)?:error("Choose a sample.")
            val (base,copy)=independentAsset(d,source)
            val next=base.copy(project=base.project.instrument(track){i->
                i.editLayer(pad,layer){it.load(copy)}.copy(mode=if(pad<0)1 else 2)})
            require(next.valid());next
        },"Independent sound assigned. Changes to this pad will not modify another sample slot.")
    }'''
patch(app+'audio/AudioService.kt',(old_assign,new_assign))
old_clip='''    fun sampleClip(asset: Int,slot: Int){projectEdit{p->val a=p.asset(asset)?:error("Choose a sample.");val target=if(p.clip(slot)==null)slot else p.emptySlot(slot%ProjectLimits.TRACKS)?:error("This track has no empty slots.")
        p.put(Clip(target,a.name.take(64),(a.frames.toDouble()/a.rate*mutableState.value.bpm/60).coerceAtLeast(.0625),asset=a.id,last=a.frames))}}'''
new_clip='''    fun sampleClip(asset: Int,slot: Int){work("Adding independent audio clip",{d->
        val source=d.project.asset(asset)?:error("Choose a sample.")
        val target=if(d.project.clip(slot)==null)slot else d.project.emptySlot(slot%ProjectLimits.TRACKS)?:error("This track has no empty slots.")
        val (base,copy)=independentAsset(d,source)
        base.copy(project=base.project.put(Clip(target,copy.name.take(64),
            (copy.frames.toDouble()/copy.rate*d.bpm/60).coerceAtLeast(.0625),asset=copy.id,last=copy.frames)))
    },"Independent audio clip added.")}'''
patch(app+'audio/AudioService.kt',(old_clip,new_clip))
patch(app+'workspace/SamplePanels.kt',
    ('Text("SAMPLES · ${s.project.assets.size}/64"','Text("SAMPLES · ${s.project.assets.size}/${ProjectLimits.ASSETS}"'),
    ('''    if(matches.isEmpty())Text("No samples match. Import sounds or load the starter kit from Drum rack.",modifier=Modifier.padding(vertical=16.dp),color=Muted)''',
     '''    var page by rememberSaveable(query,favorites,group){mutableIntStateOf(0)}
    val perPage=32
    val pages=maxOf(1,(matches.size+perPage-1)/perPage)
    if(matches.isEmpty())Text("No samples match. Import sounds or load the starter kit from Drum rack.",modifier=Modifier.padding(vertical=16.dp),color=Muted)
    if(matches.size>perPage)Tools{
        Action("Previous page",page>0){page--}
        Text("Page ${page+1} / ${pages}",fontSize=12.sp,color=Muted)
        Action("Next page",page+1<pages){page++}
    }'''),
    ('    matches.forEach{a->OutlinedButton','    matches.drop(page*perPage).take(perPage).forEach{a->OutlinedButton'))
patch(app+'workspace/PackBrowser.kt',
    ("Only sounds you load use the project's 64 source slots.",
     "Only sounds you load use the project's ${com.weskestis.astrastudio.project.ProjectLimits.ASSETS} source slots."))
patch('app/build.gradle.kts',('versionCode = 15','versionCode = 16'),
      ('versionName = "0.14.0-sampling"','versionName = "0.15.0-independent-assets"'))
patch('docs/CAPACITY.md',
    ('| Source assets | 64 |','| Source assets | 1,024 independent project asset slots |'),
    ('one of the same 64 asset slots','one of the same 1,024 asset slots'))
patch('docs/SAMPLER.md',
    ('**64 sources**','**1,024 sources**'),('64 slots','1,024 slots'))
patch('docs/SOUND_PACKS.md',
    ('project source assets 64','project source assets 1,024'),('those 64 slots','those 1,024 slots'))

native_test='''    static_assert(project::kAssets == 1024, "project asset slots must match capacity schema");
    { // Native boundary: #1023 must play; #1024 must fail safely.
        auto last=zone();last.asset=project::kAssets-1;
        project::Samples highSources{};highSources[last.asset]=source;
        sampler::LayerVoice highVoice;
        highVoice.start(highSources,last,{},60,1.0f,48000,false);
        float energy=0;
        inRender=true;
        for(int i=0;i<2000;++i)energy+=std::abs(highVoice.tick(*kernel).l);
        inRender=false;
        check(energy>0.1f,"last valid sample ID plays");
        // The positive boundary is verified by the real sampler voice producing audio.
        last.asset=project::kAssets;
        highVoice.start(highSources,last,{},60,1.0f,48000,false);
        check(!highVoice.active(),"first invalid sample ID cannot play");
        // Invalid boundary is verified by the sample player remaining inactive.
    }
'''
patch(cpp+'tests/LayerSamplingTests.cpp',
    ('    extra.fill(z);extra[0].pitch=12;',native_test+'    extra.fill(z);extra[0].pitch=12;'))
ktest='''    @Test fun asset1024CapacityAndBoundary() {
        val waveform=List(1024){0f}
        val last=AudioAsset(1023,"Last sample","independent_1023.wav",48000,48000,waveform)
        val d=doc(Project(assets=listOf(last)))
        assertTrue(d.valid())
        assertEquals(d,ProjectCodec.decode(ProjectCodec.encode(d)))
        assertFalse(doc(Project(assets=listOf(last.copy(id=1024)))).valid())
        val second=last.copy(id=1000,file="independent_1000.wav")
        assertTrue(doc(Project(assets=listOf(last,second))).valid())
        assertFalse(doc(Project(assets=listOf(last,last))).valid())
    }
'''
patch('app/src/test/java/com/weskestis/astrastudio/project/CapacityTests.kt',
    ('    @Test fun trackFiftyHasEightIndependentClips()',ktest+'    @Test fun trackFiftyHasEightIndependentClips()'))

# New-format unit tests: each preset load makes independent source copies;
# project asset capacity is 1,024, not the previous 64.
patch('app/src/test/java/com/weskestis/astrastudio/project/SamplingTests.kt',
    ('@Test fun presetLoadDeduplicatesCopiesInSameProject()',
     '@Test fun presetLoadCreatesIndependentCopiesInSameProject()'),
    ('assertEquals(1,two.project.assets.size);assertEquals(1,audio.listFiles()!!.size);assertEquals(two.project.instruments[0],two.project.instruments[49])',
     'assertEquals(2,two.project.assets.size);assertEquals(2,audio.listFiles()!!.size);assertNotEquals(two.project.instruments[0],two.project.instruments[49])'))
patch('app/src/test/java/com/weskestis/astrastudio/project/StorageTests.kt',
    ('val full=Project(assets=List(64){asset(it,1)})',
     'val full=Project(assets=List(ProjectLimits.ASSETS){asset(it,1)})'),
    ('full.copy(assets=full.assets+asset(64,1))',
     'full.copy(assets=full.assets+asset(ProjectLimits.ASSETS,1))'))

# Regenerate both native and Kotlin constants from the single schema.
import subprocess
subprocess.run(['python3','tools/generate_capacity_schema.py'],cwd=root,check=True)
changed.extend([cpp+'core/Limits.h',app+'project/ProjectLimits.kt'])

# Update only existing entries in the pinned source manifest; new patch tooling
# remains an independent development tool and is not smuggled into signed assets.
manifest=root/'SOURCE_MANIFEST.sha256'
lines=manifest.read_text().splitlines()
updated=[]
for line in lines:
    digest,sep,path=line.partition('  ')
    if not sep:raise ValueError(f'invalid source manifest line {line[:40]}')
    f=root/path
    if not f.is_file():raise FileNotFoundError(path)
    updated.append(f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {path}')
manifest.write_text('\n'.join(updated)+'\n')
print('Astra capacity 1024 and independent assignment migration complete.')
print('Files edited:',len(set(changed)),'listed in SOURCE_MANIFEST.sha256.')