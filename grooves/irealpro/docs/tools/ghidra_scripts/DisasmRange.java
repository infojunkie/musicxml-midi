import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;

public class DisasmRange extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long start = Long.decode(args[0]);
        long end = Long.decode(args[1]);
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        Address a = sp.getAddress(start);
        Address b = sp.getAddress(end);
        StringBuilder sb = new StringBuilder();
        InstructionIterator it = currentProgram.getListing().getInstructions(
            new AddressSet(a, b), true);
        while (it.hasNext()) {
            Instruction i = it.next();
            sb.append(i.getAddress()).append(' ').append(i).append('\n');
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/disasm_range.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote disasm_range.txt chars=" + sb.length());
    }
}
