import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;

public class Disasm extends GhidraScript {
    public void run() throws Exception {
        String in = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/disasm_addrs.txt";
        String out = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/disasm.txt";
        StringBuilder sb = new StringBuilder();
        for (String raw : java.nio.file.Files.readAllLines(java.nio.file.Paths.get(in))) {
            String a=raw.trim(); if (a.isEmpty()) continue;
            long off=(a.startsWith("0x")||a.startsWith("0X"))?Long.decode(a):Long.parseUnsignedLong(a,16);
            Address addr=currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(off);
            Function f=getFunctionAt(addr);
            sb.append("### FUN_").append(Long.toHexString(off)).append('\n');
            if (f==null) { sb.append("NO_FUNCTION\n"); continue; }
            InstructionIterator it=currentProgram.getListing().getInstructions(f.getBody(),true);
            while(it.hasNext()){ Instruction i=it.next(); sb.append(i.getAddress()).append(' ').append(i).append('\n'); }
        }
        FileWriter fw=new FileWriter(out); fw.write(sb.toString()); fw.close();
        println("wrote "+out+" chars="+sb.length());
    }
}
